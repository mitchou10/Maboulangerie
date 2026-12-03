import os

os.environ.setdefault("S3_BUCKET", "test")

from app.worker import app, ping  # noqa: E402


def test_the_worker_declares_its_three_tasks_on_its_queue() -> None:
    names = {definition["name"] for definition in app._maboulangerie_definitions}
    assert names == {"profile", "query", "chart"}
    assert app.conf.task_default_queue == "spreadsheet"


def test_ping() -> None:
    assert ping() == "pong"
