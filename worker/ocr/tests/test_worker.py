from app.worker import ping


def test_ping() -> None:
    assert ping.run() == "pong"


def test_the_worker_runs_without_a_registry_configured() -> None:
    # No MABOULANGERIE_URL / MABOULANGERIE_API_KEY: importing the worker must not need a backend.
    from app import worker

    assert worker.app.main == "worker_ocr"
