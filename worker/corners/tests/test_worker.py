from app.worker import ping
from tests.test_corners import FakeS3, photo


def test_ping() -> None:
    assert ping.run() == "pong"


def test_the_worker_consumes_the_corners_queue_and_runs_without_a_registry_configured() -> None:
    # No MABOULANGERIE_URL / MABOULANGERIE_API_KEY: importing the worker must not need a backend.
    from app import worker

    assert worker.app.main == "worker_corners"
    assert worker.app.conf.task_default_queue == "corners"


def test_the_handler_logs_and_returns_the_corners_of_the_page(monkeypatch) -> None:
    from app import worker

    monkeypatch.setenv("S3_BUCKET", "bucket")
    monkeypatch.setattr(worker, "s3_client", lambda: FakeS3(photo()))
    sent: list[str] = []

    class Task:
        input = {"s3_key": "a.jpg"}
        params: dict = {}

        def info(self, message: str) -> None:
            sent.append(message)

    result = worker.corners(Task())

    assert result["s3_key"] == "a.jpg" and len(result["corners"]) == 4
    assert "a.jpg" in sent[0] and sent[-1] == f"Done: confidence {result['confidence']}"
