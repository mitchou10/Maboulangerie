from app.worker import ping
from tests.test_entities import FakeEngine, box


def test_ping() -> None:
    assert ping.run() == "pong"


def test_the_worker_consumes_the_entities_queue_and_runs_without_a_registry_configured() -> None:
    # No MABOULANGERIE_URL / MABOULANGERIE_API_KEY: importing the worker must not need a backend.
    from app import worker

    assert worker.app.main == "worker_entities"
    assert worker.app.conf.task_default_queue == "entities"


def test_the_handler_reports_progress_and_returns_the_entities(monkeypatch) -> None:
    from app import entities, worker

    monkeypatch.setattr(entities, "get_engine", lambda: FakeEngine({"client": ["Martin"]}))
    sent: list[tuple[str, object]] = []

    class Task:
        input = {
            "pages": [
                {"page": 1, "bboxes": [box("Mme Martin", 0.1, 0.1)]},
                {"page": 2, "bboxes": [box("Martin SARL", 0.1, 0.1)]},
            ],
            "entities": [{"label": "client", "description": "Le client"}],
        }
        params = {"threshold": 0.4}

        def info(self, message: str) -> None:
            sent.append(("info", message))

        def progress(self, current: int, total: int, message: str = "") -> None:
            sent.append(("progress", (current, total)))

    result = worker.entities(Task())

    assert [(e["page"], e["text"]) for e in result["entities"]] == [(1, "Martin"), (2, "Martin")]
    assert [v for k, v in sent if k == "progress"] == [(1, 2), (2, 2)]
    assert sent[-1] == ("info", "Done: 2 entity occurrence(s)")
