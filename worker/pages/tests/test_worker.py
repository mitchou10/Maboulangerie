import io

from PIL import Image

from tests.test_pages import FakeS3


def test_ping() -> None:
    from app.worker import ping

    assert ping.run() == "pong"


def test_the_worker_consumes_the_pages_queue_and_runs_without_a_registry_configured() -> None:
    # No MABOULANGERIE_URL / MABOULANGERIE_API_KEY: importing the worker must not need a backend.
    from app import worker

    assert worker.app.main == "worker_pages"
    assert worker.app.conf.task_default_queue == "pages"


def test_the_handler_reports_progress_and_returns_the_pages(monkeypatch) -> None:
    monkeypatch.setenv("S3_BUCKET", "bucket")
    from app import worker

    out = io.BytesIO()
    Image.new("RGB", (100, 100), "white").save(
        out, format="PDF", save_all=True, append_images=[Image.new("RGB", (100, 100), "white")]
    )
    s3 = FakeS3(out.getvalue())
    monkeypatch.setattr(worker, "s3_client", lambda: s3)
    sent: list[tuple[str, object]] = []

    class Task:
        input = {"s3_key": "a/doc.pdf"}
        params: dict = {}

        def info(self, message: str) -> None:
            sent.append(("info", message))

        def progress(self, current: int, total: int, message: str = "") -> None:
            sent.append(("progress", (current, total)))

    result = worker.pages(Task())

    assert [p["s3_key"] for p in result["pages"]] == [
        "a/pages/doc.pdf/1.jpg",
        "a/pages/doc.pdf/2.jpg",
    ]
    assert [v for k, v in sent if k == "progress"] == [(1, 2), (2, 2)]
