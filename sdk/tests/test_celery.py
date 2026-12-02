import pytest
from celery import Celery

from maboulangerie_sdk.celery import attach_from_env


def test_without_configuration_nothing_is_attached(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MABOULANGERIE_URL", raising=False)
    monkeypatch.delenv("MABOULANGERIE_API_KEY", raising=False)

    assert attach_from_env(Celery("t"), service="OCR") is None


def test_with_configuration_an_agent_is_returned(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MABOULANGERIE_URL", "http://backend")
    monkeypatch.setenv("MABOULANGERIE_API_KEY", "mbk_x")

    agent = attach_from_env(Celery("t"), service="OCR", version="9")

    assert agent is not None
    assert (agent.service, agent.version) == ("OCR", "9")
