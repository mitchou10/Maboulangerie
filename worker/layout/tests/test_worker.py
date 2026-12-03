from app.worker import ping
from tests.test_layout import FakeS3, document


def test_ping() -> None:
    assert ping.run() == "pong"


def test_the_worker_consumes_the_layout_queue_and_runs_without_a_registry_configured() -> None:
    # No MABOULANGERIE_URL / MABOULANGERIE_API_KEY: importing the worker must not need a backend.
    from app import worker

    assert worker.app.main == "worker_layout"
    assert worker.app.conf.task_default_queue == "layout"


def test_the_handler_logs_and_returns_the_regions_of_the_page(monkeypatch) -> None:
    from app import worker

    monkeypatch.setenv("S3_BUCKET", "bucket")
    monkeypatch.setattr(worker, "s3_client", lambda: FakeS3(document()))
    sent: list[str] = []

    class Task:
        input = {"s3_key": "a.png"}
        params = {"threshold": 0.4}

        def info(self, message: str) -> None:
            sent.append(message)

    result = worker.layout(Task())

    assert result["s3_key"] == "a.png"
    assert "table" in [box["label"] for box in result["bboxes"]]
    assert "a.png" in sent[0] and sent[-1] == f"Done: {len(result['bboxes'])} region(s) kept"
