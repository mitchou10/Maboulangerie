import os

os.environ.setdefault("S3_BUCKET", "test")

from app.worker import app, ping  # noqa: E402


def test_the_worker_declares_its_task_on_its_queue() -> None:
    names = {definition["name"] for definition in app._maboulangerie_definitions}
    assert names == {"transcribe"}
    assert app.conf.task_default_queue == "stt"


def test_ping() -> None:
    assert ping() == "pong"
