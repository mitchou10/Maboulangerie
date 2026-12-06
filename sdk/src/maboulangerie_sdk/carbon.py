"""What a task consumes: its energy and its CO2, measured in the worker with CodeCarbon.

`run_task` measures the handler of every task, from its first line to its last, and sends the
result to the backend with the end of the task (`complete` or `fail`: a task that fails consumed
energy too). Measuring is an extra and never gets in the way: whatever goes wrong here (CodeCarbon
missing or broken, a hardware it does not know), the task runs and finishes as if nothing was
measured, and the backend simply has no measure for it.

Needs the ``carbon`` extra (``pip install maboulangerie-sdk[carbon]``). Without it, or with
``MABOULANGERIE_CARBON=false``, nothing is measured.

Nothing leaves the platform. The tracker is CodeCarbon's *offline* one, with no output at all: no
geolocation request, nothing sent to the CodeCarbon API, no ``emissions.csv``, whatever a
``.codecarbon.config`` file or a ``CODECARBON_*`` variable says. The CO2 is computed from the energy
and the carbon intensity of the electricity of one country (``MABOULANGERIE_CARBON_COUNTRY``, an
ISO 3166-1 alpha-3 code, ``FRA`` by default).

What is measured, and what is not:

- the energy of the **process of the task**, from the start to the end of the handler (CodeCarbon's
  ``process`` mode, so that two workers on a machine do not count each other's), not that of the
  worker when it is idle, nor Redis, S3 or the network;
- in a container the processor's power is usually **estimated** (its TDP times its load) and not
  read from a counter (RAPL, which is rarely readable there): the measure says so (`estimated`).
  The memory is always a model. These are orders of magnitude, good to compare tasks and follow a
  change, not a certified carbon accounting;
- a worker that calls a remote service (an API) does not count what happens on the other side;
- one task at a time per process: a second task that runs at the same time in the same process
  (threads) is not measured. Celery's processes (the default) each measure their own.
"""

import logging
import math
import os
import threading
import time
import uuid
from typing import Any

logger = logging.getLogger("maboulangerie_sdk")

ENABLED_ENV = "MABOULANGERIE_CARBON"
COUNTRY_ENV = "MABOULANGERIE_CARBON_COUNTRY"
DEFAULT_COUNTRY = "FRA"
# How often the memory of the process is looked at while a task runs.
MEMORY_SAMPLE_SECONDS = 0.1
# CodeCarbon's hardware modes in which the energy is a model (the TDP of the processor times its
# load, or a constant), not a counter.
ESTIMATED_CPU_MODES = ("cpu_load", "constant")


def enabled() -> bool:
    """Measuring is on unless ``MABOULANGERIE_CARBON`` says no (false, 0, no, off)."""
    return os.environ.get(ENABLED_ENV, "true").strip().lower() not in ("false", "0", "no", "off")


def _finite(value: Any) -> float | None:
    """A finite, not negative number, else None."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) and number >= 0 else None


class _PeakMemory:
    """The highest resident memory of this process while it runs (the model that is loaded
    included: that is what a limit has to hold). It looks every `MEMORY_SAMPLE_SECONDS`, and at
    the start and the end, so that even a very short task has a value."""

    def __init__(self) -> None:
        self.peak: int | None = None
        self._process = None
        try:
            import psutil

            self._process = psutil.Process()
        except Exception:  # psutil missing or unusable: no value, not a failure
            return
        self._stop = threading.Event()
        self._sample()
        self._thread = threading.Thread(target=self._run, name="maboulangerie-memory", daemon=True)
        self._thread.start()

    def _sample(self) -> None:
        try:
            rss = self._process.memory_info().rss
        except Exception:
            return
        if self.peak is None or rss > self.peak:
            self.peak = rss

    def _run(self) -> None:
        while not self._stop.wait(MEMORY_SAMPLE_SECONDS):
            self._sample()

    def stop(self) -> int | None:
        if self._process is None:
            return None
        self._stop.set()
        self._thread.join(timeout=1)
        self._sample()
        return self.peak


class Measurement:
    """A measure in progress. `stop()` ends it and gives what the backend takes (`emissions`), or
    None when nothing could be measured. It never raises, and can be called twice."""

    def __init__(self, meter: "CarbonMeter | None" = None, tracker: Any = None) -> None:
        self._meter = meter
        self._tracker = tracker
        self._done = meter is None
        if meter is not None:
            self._memory = _PeakMemory()
            self._wall = time.perf_counter()
            self._cpu = time.process_time()

    def stop(self) -> dict | None:
        if self._done:
            return None
        self._done = True
        meter, tracker = self._meter, self._tracker
        try:
            data = tracker.stop_task()
            wall = time.perf_counter() - self._wall
            cpu = time.process_time() - self._cpu
            peak = self._memory.stop()
            return _payload(data, tracker, cpu / wall * 100 if wall > 0 else None, peak)
        except Exception as error:
            logger.warning("Could not measure the task: %s", error)
            return None
        finally:
            self._memory.stop()  # also when the tracker failed: the thread must not run on
            meter._release()


_INERT = Measurement()


class CarbonMeter:
    """One per process: it holds the tracker, which takes a few seconds to find the hardware (see
    `warm_up`) and measures one task at a time."""

    def __init__(self, country: str | None = None, *, tracker_factory: Any = None) -> None:
        self.country = country or os.environ.get(COUNTRY_ENV) or DEFAULT_COUNTRY
        self._factory = tracker_factory
        self._tracker: Any = None
        self._broken = False
        # Held from `start()` to `stop()`: a tracker measures one task at a time.
        self._busy = threading.Lock()

    def _build(self) -> Any:
        if self._tracker is None:
            if self._factory is not None:
                self._tracker = self._factory()
            else:
                # Said before the tracker is made: it also writes about its configuration.
                logging.getLogger("codecarbon").setLevel(logging.ERROR)
                from codecarbon import OfflineEmissionsTracker

                self._tracker = OfflineEmissionsTracker(
                    country_iso_code=self.country,
                    # Of this process only: workers sharing a machine do not count each other.
                    tracking_mode="process",
                    measure_power_secs=1,
                    # No output at all, which also overrides a `.codecarbon.config` or a
                    # CODECARBON_* variable that asks for the API or a file.
                    output_methods=[],
                    log_level="error",
                    # Celery's processes each have a tracker: without this the others refuse.
                    allow_multiple_runs=True,
                )
        return self._tracker

    def warm_up(self) -> None:
        """Finds the hardware now, so that the first task does not wait for it (about 3 seconds)."""
        if self._broken or not self._busy.acquire(blocking=False):
            return
        try:
            tracker = self._build()
            tracker.start_task("warm-up")
            tracker.stop_task()
        except Exception as error:
            self._give_up(error)
        finally:
            self._busy.release()

    def start(self) -> Measurement:
        """Starts measuring a task. Never raises: when it can't, the measure is just empty."""
        if self._broken:
            return _INERT
        if not self._busy.acquire(blocking=False):
            logger.debug("A task is already measured in this process: this one is not")
            return _INERT
        try:
            tracker = self._build()
            tracker.start_task(str(uuid.uuid4()))
            return Measurement(self, tracker)
        except Exception as error:
            self._busy.release()
            self._give_up(error)
            return _INERT

    def _give_up(self, error: Exception) -> None:
        # Not tried again for every task: it would be slow, and as broken each time.
        self._broken = True
        logger.warning("Not measuring the tasks (%s: %s)", type(error).__name__, error)

    def _release(self) -> None:
        if self._busy.locked():
            self._busy.release()


def _is_estimated(tracker: Any) -> bool | None:
    """True when the energy of the processor is a model (see `ESTIMATED_CPU_MODES`), False when it
    is read from a counter, None when the tracker does not tell. Reads what CodeCarbon does not
    publish, so anything unexpected is "unknown"."""
    try:
        for hardware in tracker._hardware:
            if type(hardware).__name__ == "CPU":
                return str(hardware._mode) in ESTIMATED_CPU_MODES
    except Exception:
        pass
    return None


def _payload(data: Any, tracker: Any, cpu_percent: float | None, peak: int | None) -> dict | None:
    """What the backend takes (see `TaskEmissions` there): None when the energy or the CO2 of the
    task is not a usable number, otherwise those and what could be told, with the rest left out."""
    energy, emissions = _finite(data.energy_consumed), _finite(data.emissions)
    if energy is None or emissions is None:
        return None
    gpu = (_finite(getattr(data, "gpu_count", 0)) or 0) > 0
    fields = {
        "energy_kwh": energy,
        "emissions_kg": emissions,
        "duration_seconds": _finite(data.duration),
        "cpu_energy_kwh": _finite(data.cpu_energy),
        "ram_energy_kwh": _finite(data.ram_energy),
        "gpu_energy_kwh": _finite(data.gpu_energy) if gpu else None,
        "cpu_power_watts": _finite(data.cpu_power),
        "ram_power_watts": _finite(data.ram_power),
        "gpu_power_watts": _finite(data.gpu_power) if gpu else None,
        "cpu_utilisation_percent": _finite(cpu_percent),
        "ram_peak_bytes": peak,
        "estimated": _is_estimated(tracker),
        "country_iso_code": data.country_iso_code or None,
        "codecarbon_version": data.codecarbon_version or None,
    }
    return {key: value for key, value in fields.items() if value is not None}


# -- one meter per process ---------------------------------------------------------------------

_meter: CarbonMeter | None = None
_meter_pid: int | None = None
_meter_lock = threading.Lock()


def get_meter() -> CarbonMeter | None:
    """The meter of this process, or None when measuring is off or CodeCarbon is not installed.
    A process that was forked (Celery's) has its own, never the one of its parent."""
    global _meter, _meter_pid
    if not enabled():
        return None
    with _meter_lock:
        if _meter is None or _meter_pid != os.getpid():
            try:
                import codecarbon  # noqa: F401
            except ImportError:
                logger.info("codecarbon is not installed: the tasks are not measured")
                return None
            _meter, _meter_pid = CarbonMeter(), os.getpid()
        return _meter


def warm_up() -> None:
    """Finds the hardware of this process now (see `CarbonMeter.warm_up`), if measuring is on."""
    meter = get_meter()
    if meter is not None:
        meter.warm_up()


def start_measure(meter: CarbonMeter | None = None) -> Measurement:
    """Starts measuring a task with `meter` (the one of this process by default). Whatever
    happens, it gives a `Measurement` whose `stop()` may be called."""
    meter = meter or get_meter()
    return meter.start() if meter is not None else _INERT
