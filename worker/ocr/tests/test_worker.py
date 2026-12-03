from app.worker import ping
from tests.test_ocr import FakeS3, png


def test_ping() -> None:
    assert ping.run() == "pong"


def test_the_worker_runs_without_a_registry_configured() -> None:
    # No MABOULANGERIE_URL / MABOULANGERIE_API_KEY: importing the worker must not need a backend.
    from app import worker

    assert worker.app.main == "worker_ocr"


def test_the_handler_logs_and_returns_the_boxes_of_the_page(monkeypatch) -> None:
    from app import worker

    monkeypatch.setenv("S3_BUCKET", "bucket")
    monkeypatch.setattr(worker, "s3_client", lambda: FakeS3(png("Facture 2026-0042")))
    sent: list[str] = []

    class Task:
        input = {"s3_key": "a.png"}
        params = {"threshold": 0.4}

        def info(self, message: str) -> None:
            sent.append(message)

    result = worker.ocr(Task())

    assert result["s3_key"] == "a.png"
    assert [box["text"] for box in result["bboxes"]] == ["Facture 2026-0042"]
    assert "a.png" in sent[0] and sent[-1] == "Done: 1 box(es) kept"
