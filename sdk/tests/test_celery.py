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


def test_the_queue_defaults_to_the_workers_default_queue(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MABOULANGERIE_URL", "http://backend")
    monkeypatch.setenv("MABOULANGERIE_API_KEY", "mbk_x")
    monkeypatch.delenv("MABOULANGERIE_QUEUE", raising=False)

    default = attach_from_env(Celery("t"), service="OCR")
    explicit = attach_from_env(Celery("t"), service="OCR", queue="ocr")

    assert (default.queue, explicit.queue) == ("celery", "ocr")


def test_the_queue_can_come_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MABOULANGERIE_URL", "http://backend")
    monkeypatch.setenv("MABOULANGERIE_API_KEY", "mbk_x")
    monkeypatch.setenv("MABOULANGERIE_QUEUE", "from-env")

    assert attach_from_env(Celery("t"), service="OCR").queue == "from-env"


def test_tasks_declared_after_the_agent_is_made_are_registered(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from maboulangerie_sdk.celery import task_handler

    monkeypatch.setenv("MABOULANGERIE_URL", "http://backend")
    monkeypatch.setenv("MABOULANGERIE_API_KEY", "mbk_x")
    app = Celery("t", set_as_current=False)
    agent = attach_from_env(app, service="OCR")
    assert agent._declared_tasks() == []

    @task_handler(app, "ocr")
    def ocr(task):
        return None

    assert [t["name"] for t in agent._declared_tasks()] == ["ocr"]
