import io

from PIL import Image

from app.worker import ping
from tests.test_anonymise import FakeS3, encoded


def test_ping() -> None:
    assert ping.run() == "pong"


def test_the_worker_consumes_the_anonymiser_queue_and_runs_without_a_registry_configured() -> None:
    # No MABOULANGERIE_URL / MABOULANGERIE_API_KEY: importing the worker must not need a backend.
    from app import worker

    assert worker.app.main == "worker_anonymiser"
    assert worker.app.conf.task_default_queue == "anonymiser"


def test_the_handler_logs_and_returns_the_key_of_the_anonymised_image(monkeypatch) -> None:
    from app import worker

    monkeypatch.setenv("S3_BUCKET", "bucket")
    s3 = FakeS3(encoded(Image.new("RGB", (100, 50), "white")))
    monkeypatch.setattr(worker, "s3_client", lambda: s3)
    sent: list[str] = []

    class Task:
        input = {
            "s3_key": "scans/a.png",
            "bboxes": [
                {"type": "fill", "x": 0, "y": 0, "width": 0.5, "height": 0.5, "color": "#ff0000"},
                {"type": "blur", "x": 0.5, "y": 0.5, "width": 0.5, "height": 0.5},
                {"type": "fill", "x": 0.6, "y": 0, "width": 0.2, "height": 0.2},
            ],
        }
        params = {"padding": 1}

        def info(self, message: str) -> None:
            sent.append(message)

    result = worker.anonymise_task(Task())

    assert result == {"s3_key": "scans/anonymised/a.png"}
    out = Image.open(io.BytesIO(s3.objects[("bucket", "scans/anonymised/a.png")])).convert("RGB")
    assert out.getpixel((10, 10)) == (255, 0, 0)
    assert sent[0] == "Anonymising scans/a.png: 2 fill, 1 blur"
    assert sent[-1] == "Done: scans/anonymised/a.png"
