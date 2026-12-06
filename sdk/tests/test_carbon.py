import logging
import math
import os
import socket
import sys
import threading
import time
from types import SimpleNamespace

import pytest

from maboulangerie_sdk import carbon
from maboulangerie_sdk.carbon import CarbonMeter, Measurement


class CPU:  # named like CodeCarbon's, which `estimated` is read from
    def __init__(self, mode: str) -> None:
        self._mode = mode


def data(**overrides) -> SimpleNamespace:
    """What CodeCarbon's `stop_task` gives for a task."""
    values = {
        "energy_consumed": 4e-4,
        "emissions": 2e-5,
        "duration": 3.5,
        "cpu_energy": 3e-4,
        "ram_energy": 5e-5,
        "gpu_energy": 0.0,
        "cpu_power": 28.5,
        "ram_power": 4.0,
        "gpu_power": 0.0,
        "gpu_count": 0,
        "country_iso_code": "FRA",
        "codecarbon_version": "3.3.3",
    }
    return SimpleNamespace(**{**values, **overrides})


class FakeTracker:
    def __init__(self, result=None, mode: str | None = "cpu_load") -> None:
        self.result = result if result is not None else data()
        self._hardware = [CPU(mode)] if mode else []
        self.started: list[str | None] = []
        self.stopped = 0
        self.fail_start = False
        self.fail_stop = False

    def start_task(self, name=None) -> None:
        if self.fail_start:
            raise RuntimeError("no hardware")
        self.started.append(name)

    def stop_task(self):
        if self.fail_stop:
            raise RuntimeError("lost")
        self.stopped += 1
        return self.result


def meter_with(tracker: FakeTracker) -> CarbonMeter:
    return CarbonMeter("FRA", tracker_factory=lambda: tracker)


def test_a_task_is_measured_from_its_start_to_its_stop() -> None:
    tracker = FakeTracker()
    meter = meter_with(tracker)

    measurement = meter.start()
    time.sleep(0.05)
    emissions = measurement.stop()

    assert len(tracker.started) == 1 and tracker.stopped == 1
    assert emissions["energy_kwh"] == 4e-4 and emissions["emissions_kg"] == 2e-5
    assert emissions["duration_seconds"] == 3.5
    assert (emissions["cpu_energy_kwh"], emissions["ram_energy_kwh"]) == (3e-4, 5e-5)
    assert (emissions["cpu_power_watts"], emissions["ram_power_watts"]) == (28.5, 4.0)
    assert (emissions["country_iso_code"], emissions["codecarbon_version"]) == ("FRA", "3.3.3")
    # The load of the process and the memory it had while the task ran.
    assert emissions["cpu_utilisation_percent"] >= 0
    assert emissions["ram_peak_bytes"] > 0


def test_the_gpu_is_only_told_when_there_is_one() -> None:
    without = meter_with(FakeTracker(data(gpu_count=0))).start().stop()
    with_gpu = (
        meter_with(FakeTracker(data(gpu_count=1, gpu_energy=1e-4, gpu_power=60.0))).start().stop()
    )

    assert "gpu_energy_kwh" not in without and "gpu_power_watts" not in without
    assert (with_gpu["gpu_energy_kwh"], with_gpu["gpu_power_watts"]) == (1e-4, 60.0)


@pytest.mark.parametrize(
    ("mode", "estimated"),
    [
        ("cpu_load", True),  # the TDP of the processor times its load
        ("constant", True),
        ("intel_rapl", False),  # read from a counter
        ("apple_powermetrics", False),
        (None, None),  # the tracker does not tell
    ],
)
def test_the_energy_is_said_to_be_estimated_unless_a_counter_was_read(
    mode: str | None, estimated: bool | None
) -> None:
    emissions = meter_with(FakeTracker(mode=mode)).start().stop()

    assert emissions.get("estimated") is estimated


def test_a_tracker_that_hides_its_hardware_is_unknown_not_an_error() -> None:
    tracker = FakeTracker()
    del tracker._hardware

    assert meter_with(tracker).start().stop().get("estimated") is None


@pytest.mark.parametrize(
    "bad", [{"energy_consumed": math.nan}, {"emissions": -1}, {"energy_consumed": None}]
)
def test_a_result_that_is_not_a_usable_number_is_no_measure(bad: dict) -> None:
    assert meter_with(FakeTracker(data(**bad))).start().stop() is None


def test_numbers_that_are_off_are_left_out_not_sent() -> None:
    emissions = meter_with(FakeTracker(data(cpu_power=math.inf, ram_energy=-5))).start().stop()

    assert emissions["energy_kwh"] == 4e-4
    assert "cpu_power_watts" not in emissions and "ram_energy_kwh" not in emissions


def test_a_tracker_that_cannot_start_means_no_measure_and_is_not_tried_again(caplog) -> None:
    tracker = FakeTracker()
    tracker.fail_start = True
    made = []
    meter = CarbonMeter("FRA", tracker_factory=lambda: made.append(1) or tracker)

    with caplog.at_level(logging.WARNING, logger="maboulangerie_sdk"):
        first = meter.start()
        second = meter.start()

    assert first.stop() is None and second.stop() is None
    assert "Not measuring the tasks" in caplog.text and "no hardware" in caplog.text
    assert made == [1]  # slow, and as broken each time: not again
    # The lock is free: nothing is stuck.
    assert meter._busy.acquire(blocking=False)


def test_a_tracker_that_fails_at_the_end_gives_no_measure_and_frees_the_meter(caplog) -> None:
    tracker = FakeTracker()
    meter = meter_with(tracker)
    measurement = meter.start()
    tracker.fail_stop = True

    with caplog.at_level(logging.WARNING, logger="maboulangerie_sdk"):
        assert measurement.stop() is None

    assert "Could not measure the task" in caplog.text
    tracker.fail_stop = False
    assert meter.start().stop() is not None  # the next task is measured


def test_the_memory_sampler_stops_even_when_the_tracker_fails() -> None:
    tracker = FakeTracker()
    meter = meter_with(tracker)
    measurement = meter.start()
    tracker.fail_stop = True

    measurement.stop()

    assert not [t for t in threading.enumerate() if t.name == "maboulangerie-memory"]


def test_a_second_task_at_the_same_time_in_a_process_is_not_measured() -> None:
    tracker = FakeTracker()
    meter = meter_with(tracker)

    first = meter.start()
    second = meter.start()  # another thread of the same process
    assert second.stop() is None
    first_emissions = first.stop()

    assert first_emissions is not None and len(tracker.started) == 1
    assert meter.start().stop() is not None  # free again


def test_stopping_twice_is_harmless() -> None:
    meter = meter_with(FakeTracker())
    measurement = meter.start()

    assert measurement.stop() is not None
    assert measurement.stop() is None
    assert meter.start().stop() is not None


def test_warming_up_finds_the_hardware_once_and_does_not_keep_the_meter_busy() -> None:
    tracker = FakeTracker()
    meter = meter_with(tracker)

    meter.warm_up()

    assert tracker.started == ["warm-up"] and tracker.stopped == 1
    assert meter.start().stop() is not None


def test_a_warm_up_that_fails_is_given_up_quietly(caplog) -> None:
    tracker = FakeTracker()
    tracker.fail_start = True
    meter = meter_with(tracker)

    with caplog.at_level(logging.WARNING, logger="maboulangerie_sdk"):
        meter.warm_up()

    assert meter.start().stop() is None


def test_an_inert_measurement_gives_nothing() -> None:
    assert Measurement().stop() is None


# --- turning it on and off ---------------------------------------------------------------------


@pytest.mark.parametrize("value", ["false", "FALSE", "0", "no", "off", " False "])
def test_the_environment_can_turn_measuring_off(monkeypatch, value: str) -> None:
    monkeypatch.setenv("MABOULANGERIE_CARBON", value)

    assert not carbon.enabled()
    assert carbon.get_meter() is None
    assert carbon.start_measure().stop() is None


@pytest.mark.parametrize("value", [None, "true", "1", "yes", ""])
def test_measuring_is_on_by_default(monkeypatch, value: str | None) -> None:
    if value is None:
        monkeypatch.delenv("MABOULANGERIE_CARBON")
    else:
        monkeypatch.setenv("MABOULANGERIE_CARBON", value)

    assert carbon.enabled()


def test_without_codecarbon_nothing_is_measured_and_nothing_breaks(monkeypatch) -> None:
    monkeypatch.setenv("MABOULANGERIE_CARBON", "true")
    monkeypatch.setattr(carbon, "_meter", None)
    monkeypatch.setitem(sys.modules, "codecarbon", None)  # `import codecarbon` fails

    assert carbon.get_meter() is None
    assert carbon.start_measure().stop() is None
    carbon.warm_up()  # nothing to do, no error


def test_each_process_has_its_own_meter(monkeypatch) -> None:
    monkeypatch.setenv("MABOULANGERIE_CARBON", "true")
    monkeypatch.setattr(carbon, "_meter", None)

    parent = carbon.get_meter()
    assert carbon.get_meter() is parent
    monkeypatch.setattr(os, "getpid", lambda: 1)  # a forked process of the pool
    assert carbon.get_meter() is not parent


def test_the_country_comes_from_the_environment_france_by_default(monkeypatch) -> None:
    monkeypatch.delenv("MABOULANGERIE_CARBON_COUNTRY", raising=False)
    assert CarbonMeter().country == "FRA"
    monkeypatch.setenv("MABOULANGERIE_CARBON_COUNTRY", "DEU")
    assert CarbonMeter().country == "DEU"
    assert CarbonMeter("ESP").country == "ESP"


# --- the real CodeCarbon: it stays on the platform ---------------------------------------------


def test_the_real_tracker_measures_a_task_without_any_network_nor_file(
    monkeypatch, tmp_path
) -> None:
    pytest.importorskip("codecarbon")
    # Everything that could make CodeCarbon talk to the API or write a file is asked for.
    (tmp_path / ".codecarbon.config").write_text(
        "[codecarbon]\noutput_methods=csv,api\nsave_to_api=true\napi_endpoint=https://example.invalid\n"
        "save_to_file=true\noutput_dir=" + str(tmp_path) + "\n"
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CODECARBON_OUTPUT_METHODS", "csv,api")
    monkeypatch.setenv("CODECARBON_SAVE_TO_API", "true")
    monkeypatch.setenv("CODECARBON_SAVE_TO_FILE", "true")
    monkeypatch.setenv("CODECARBON_API_ENDPOINT", "https://example.invalid")
    attempts: list[object] = []
    real_connect = socket.socket.connect

    def blocked(self, address, *args, **kwargs):
        if self.family in (socket.AF_INET, socket.AF_INET6):
            attempts.append(address)
            raise OSError("the network is closed")
        return real_connect(self, address, *args, **kwargs)

    monkeypatch.setattr(socket.socket, "connect", blocked)

    meter = CarbonMeter("FRA")  # the real tracker
    meter.warm_up()
    measurement = meter.start()
    end = time.perf_counter() + 0.3
    while time.perf_counter() < end:
        sum(i * i for i in range(2000))
    emissions = measurement.stop()

    assert attempts == []
    assert [p.name for p in tmp_path.iterdir()] == [".codecarbon.config"]  # no emissions.csv
    assert emissions is not None
    assert emissions["energy_kwh"] > 0 and emissions["emissions_kg"] > 0
    assert emissions["country_iso_code"] == "FRA"
    assert emissions["codecarbon_version"]
    assert emissions["ram_peak_bytes"] > 0
    assert isinstance(emissions.get("estimated"), bool)
