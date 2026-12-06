"""The hardware a worker runs on, told to the backend when the worker registers.

What the machine is (the model of its processor, its cores, its memory, its GPUs) and, above all,
**what the container may use of it**: in Kubernetes or Docker, ``/proc`` and ``psutil`` describe
the whole node, not the pod, so the limits are read from the cgroup (``cpu.max`` and ``memory.max``
in cgroup v2, their equivalents in v1). That is what lets the administration say "this worker has 2
cores and 4 GB" rather than the size of the node, and what tells whether a measure of energy based
on the TDP of the processor is far off.

It never raises: a value that can't be read is left out (None), and a worker always registers. It
holds nothing that identifies the machine (no host name, no address, no environment).

Only the standard library is needed; ``psutil`` (physical cores) and ``pynvml`` (GPUs) are used when
they are installed, which they are with the ``carbon`` extra.
"""

import logging
import os
import platform
from pathlib import Path
from typing import Any

logger = logging.getLogger("maboulangerie_sdk")

# A cgroup v1 memory limit "without limit" is a number close to 2**63.
NO_MEMORY_LIMIT = 1 << 60


def _read(path: Path) -> str | None:
    try:
        return path.read_text().strip()
    except (OSError, UnicodeDecodeError):
        return None


def cpu_model(root: Path = Path("/")) -> str | None:
    """The model of the processor, as the kernel tells it."""
    text = _read(root / "proc/cpuinfo")
    for line in (text or "").splitlines():
        key, _, value = line.partition(":")
        # "model name" on x86, "Model" or "Hardware" on some ARM boards.
        if key.strip().lower() in ("model name", "hardware", "model") and value.strip():
            return value.strip()
    return platform.processor() or None


def memory_total(root: Path = Path("/")) -> int | None:
    """The memory of the machine, in bytes."""
    for line in (_read(root / "proc/meminfo") or "").splitlines():
        if line.startswith("MemTotal:"):
            parts = line.split()
            try:
                return int(parts[1]) * 1024  # kB
            except (IndexError, ValueError):
                return None
    return None


def cpu_limit_cores(root: Path = Path("/")) -> float | None:
    """What the container may use of the processors, in cores (``2.0``), or None when it has no
    limit. From the cgroup quota (v2 then v1), or the cores the process is bound to when that is
    fewer than the machine's."""
    limit: float | None = None
    cpu_max = _read(root / "sys/fs/cgroup/cpu.max")  # v2: "max 100000" or "200000 100000"
    if cpu_max:
        quota, _, period = cpu_max.partition(" ")
        if quota != "max":
            try:
                limit = int(quota) / int(period or 100_000)
            except (ValueError, ZeroDivisionError):
                limit = None
    else:
        quota_text = _read(root / "sys/fs/cgroup/cpu/cpu.cfs_quota_us")  # v1: -1 without limit
        period_text = _read(root / "sys/fs/cgroup/cpu/cpu.cfs_period_us")
        try:
            if quota_text and period_text and int(quota_text) > 0:
                limit = int(quota_text) / int(period_text)
        except (ValueError, ZeroDivisionError):
            limit = None
    try:
        bound = len(os.sched_getaffinity(0))  # a cpuset restricts the cores too
        if bound < (os.cpu_count() or bound) and (limit is None or bound < limit):
            limit = float(bound)
    except (AttributeError, OSError):
        pass
    return round(limit, 2) if limit else None


def memory_limit(root: Path = Path("/")) -> int | None:
    """What the container may use of the memory, in bytes, or None when it has no limit."""
    for name in ("sys/fs/cgroup/memory.max", "sys/fs/cgroup/memory/memory.limit_in_bytes"):
        text = _read(root / name)
        if text is None or text == "max":
            continue
        try:
            value = int(text)
        except ValueError:
            continue
        if 0 < value < NO_MEMORY_LIMIT:
            return value
    return None


def physical_cores() -> int | None:
    try:
        import psutil

        return psutil.cpu_count(logical=False)
    except Exception:
        return None


def gpus() -> list[dict[str, Any]]:
    """The NVIDIA GPUs the process sees: ``[{"model", "memory_bytes"}]``, empty when there is none
    or when NVML (``pynvml``) is not there."""
    try:
        import pynvml

        pynvml.nvmlInit()
    except Exception:
        return []
    found = []
    try:
        for index in range(pynvml.nvmlDeviceGetCount()):
            handle = pynvml.nvmlDeviceGetHandleByIndex(index)
            name = pynvml.nvmlDeviceGetName(handle)
            found.append(
                {
                    "model": name.decode() if isinstance(name, bytes) else str(name),
                    "memory_bytes": int(pynvml.nvmlDeviceGetMemoryInfo(handle).total),
                }
            )
    except Exception as error:
        logger.debug("Could not read the GPUs: %s", error)
    finally:
        try:
            pynvml.nvmlShutdown()
        except Exception:
            pass
    return found


def detect(root: Path = Path("/"), *, with_gpus: bool = True) -> dict[str, Any]:
    """What is known of the hardware, for the ``hardware`` of the instance's ``info``. The
    entries that could not be read are left out. `root` is the filesystem to read (for tests)."""
    found: dict[str, Any] = {
        "cpu_model": cpu_model(root),
        "cpu_count_logical": os.cpu_count(),
        "cpu_count_physical": physical_cores(),
        # What the container may use, when it is limited: not the node's.
        "cpu_limit_cores": cpu_limit_cores(root),
        "ram_total_bytes": memory_total(root),
        "ram_limit_bytes": memory_limit(root),
        "gpus": gpus() if with_gpus else [],
        # Not the host name, nor the exact kernel: what is useful to compare machines.
        "os": f"{platform.system()} {platform.release().split('-')[0]}".strip() or None,
        "python_version": platform.python_version(),
    }
    return {key: value for key, value in found.items() if value not in (None, "")}


def safe_detect() -> dict[str, Any]:
    """`detect()` that never raises: registering must not depend on it."""
    try:
        return detect()
    except Exception as error:
        logger.warning("Could not read the hardware: %s", error)
        return {}
