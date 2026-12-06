import pytest

from maboulangerie_sdk import hardware


@pytest.fixture(autouse=True)
def nothing_measured_and_no_hardware_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    """The tests that are not about measuring must not wait for CodeCarbon to find the hardware
    (a few seconds), nor depend on the machine they run on: the ones that are, say otherwise."""
    monkeypatch.setenv("MABOULANGERIE_CARBON", "false")
    monkeypatch.setattr(hardware, "safe_detect", lambda: {})
