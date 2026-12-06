import pytest

from app.worker import classify_text, ping
from tests.test_classify import CLASSES, FakeClassifier


def test_ping() -> None:
    assert ping.run() == "pong"


def test_the_worker_consumes_the_classify_queue_and_runs_without_a_registry_configured() -> None:
    # No MABOULANGERIE_URL / MABOULANGERIE_API_KEY: importing the worker must not need a backend.
    from app import worker

    assert worker.app.main == "worker_classify"
    assert worker.app.conf.task_default_queue == "classify"


class Task:
    def __init__(self, text: str, params: dict | None = None) -> None:
        self.input = {"text": text, "classes": CLASSES}
        self.params = params or {}
        self.sent: list[tuple[str, object]] = []

    def info(self, message: str) -> None:
        self.sent.append(("info", message))

    def progress(self, current: int, total: int, message: str = "") -> None:
        self.sent.append(("progress", (current, total)))


def test_the_handler_returns_the_classification_and_logs_it(monkeypatch) -> None:
    from app import classify

    monkeypatch.setattr(classify, "get_classifier", lambda: FakeClassifier())
    task = Task("sport sport sport", {"threshold": 0.3})

    result = classify_text(task)

    assert result["label"] == "sport"
    assert task.sent[0][0] == "info"
    assert task.sent[-1] == ("info", "Done: 'sport' over 1 window(s)")
    # One window: nothing to report as progress.
    assert not [s for s in task.sent if s[0] == "progress"]


def test_the_handler_reports_the_progress_of_a_long_text(monkeypatch) -> None:
    from app import classify

    monkeypatch.setattr(classify, "get_classifier", lambda: FakeClassifier(overhead=348))
    task = Task(" ".join(["mot"] * 700))

    classify_text(task)

    progress = [value for kind, value in task.sent if kind == "progress"]
    assert progress and progress[-1][0] == progress[-1][1] > 1


def test_a_mistake_in_the_classes_fails_the_task_with_a_clear_message(monkeypatch) -> None:
    from app import classify

    monkeypatch.setattr(classify, "get_classifier", lambda: FakeClassifier())
    task = Task("texte")
    task.input["classes"] = [{"label": "a"}, {"label": "A"}]

    with pytest.raises(ValueError, match="same name"):
        classify_text(task)


def test_a_text_with_nothing_to_read_fails_the_task_with_a_clear_message(monkeypatch) -> None:
    from app import classify

    monkeypatch.setattr(classify, "get_classifier", lambda: FakeClassifier())

    with pytest.raises(ValueError, match="nothing to read"):
        classify_text(Task("   "))
