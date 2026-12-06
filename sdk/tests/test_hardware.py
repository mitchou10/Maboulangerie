from pathlib import Path

import pytest

from maboulangerie_sdk import hardware

CPUINFO = "processor : 0\nmodel name\t: Intel(R) Xeon(R) Gold 6338\nprocessor : 1\n"
MEMINFO = "MemTotal:       16384000 kB\nMemFree: 1 kB\n"


def fake_root(tmp_path: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return tmp_path


@pytest.fixture(autouse=True)
def all_cores(monkeypatch: pytest.MonkeyPatch) -> None:
    """The cores this test process is bound to must not change what a test says."""
    monkeypatch.setattr(hardware.os, "sched_getaffinity", lambda pid: set(range(64)), raising=False)
    monkeypatch.setattr(hardware.os, "cpu_count", lambda: 64)


def test_the_model_and_the_memory_are_read_from_proc(tmp_path: Path) -> None:
    root = fake_root(tmp_path, {"proc/cpuinfo": CPUINFO, "proc/meminfo": MEMINFO})

    assert hardware.cpu_model(root) == "Intel(R) Xeon(R) Gold 6338"
    assert hardware.memory_total(root) == 16384000 * 1024


def test_a_cgroup_v2_quota_is_the_limit_in_cores_and_bytes(tmp_path: Path) -> None:
    root = fake_root(
        tmp_path,
        {"sys/fs/cgroup/cpu.max": "200000 100000", "sys/fs/cgroup/memory.max": "4294967296"},
    )

    assert hardware.cpu_limit_cores(root) == 2.0
    assert hardware.memory_limit(root) == 4 * 1024**3


def test_a_cgroup_v2_without_limit_gives_none(tmp_path: Path) -> None:
    root = fake_root(
        tmp_path, {"sys/fs/cgroup/cpu.max": "max 100000", "sys/fs/cgroup/memory.max": "max"}
    )

    assert hardware.cpu_limit_cores(root) is None
    assert hardware.memory_limit(root) is None


def test_a_cgroup_v1_quota_is_read_too(tmp_path: Path) -> None:
    root = fake_root(
        tmp_path,
        {
            "sys/fs/cgroup/cpu/cpu.cfs_quota_us": "150000",
            "sys/fs/cgroup/cpu/cpu.cfs_period_us": "100000",
            "sys/fs/cgroup/memory/memory.limit_in_bytes": "2147483648",
        },
    )

    assert hardware.cpu_limit_cores(root) == 1.5
    assert hardware.memory_limit(root) == 2 * 1024**3


def test_a_cgroup_v1_without_limit_gives_none(tmp_path: Path) -> None:
    root = fake_root(
        tmp_path,
        {
            "sys/fs/cgroup/cpu/cpu.cfs_quota_us": "-1",
            "sys/fs/cgroup/cpu/cpu.cfs_period_us": "100000",
            "sys/fs/cgroup/memory/memory.limit_in_bytes": "9223372036854771712",
        },
    )

    assert hardware.cpu_limit_cores(root) is None
    assert hardware.memory_limit(root) is None


def test_the_cores_a_process_is_bound_to_limit_it_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(hardware.os, "sched_getaffinity", lambda pid: {0, 1, 2})

    assert hardware.cpu_limit_cores(tmp_path) == 3.0


def test_what_cannot_be_read_is_none_not_an_error(tmp_path: Path) -> None:
    root = fake_root(
        tmp_path,
        {
            "proc/meminfo": "MemTotal: lots kB\n",
            "sys/fs/cgroup/cpu.max": "abc def",
            "sys/fs/cgroup/memory.max": "garbage",
        },
    )

    assert hardware.memory_total(root) is None
    assert hardware.cpu_limit_cores(root) is None
    assert hardware.memory_limit(root) is None


def test_detect_leaves_out_what_is_unknown_and_has_nothing_that_identifies_the_machine(
    tmp_path: Path,
) -> None:
    found = hardware.detect(fake_root(tmp_path, {"proc/meminfo": MEMINFO}), with_gpus=False)

    assert found["ram_total_bytes"] == 16384000 * 1024
    assert found["cpu_count_logical"] == 64
    assert found["gpus"] == []
    assert "ram_limit_bytes" not in found and "cpu_limit_cores" not in found
    assert all(value not in (None, "") for value in found.values())
    assert not {"hostname", "host", "ip", "env"} & set(found)


def test_safe_detect_never_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*args, **kwargs):
        raise RuntimeError("no /proc")

    monkeypatch.setattr(hardware, "detect", broken)

    assert hardware.safe_detect() == {}
