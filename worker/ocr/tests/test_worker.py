from app.worker import ping


def test_ping() -> None:
    assert ping.run() == "pong"


def test_the_worker_runs_without_a_registry_configured() -> None:
    # No MABOULANGERIE_URL / MABOULANGERIE_API_KEY: importing the worker must not need a backend.
    from app import worker

    assert worker.app.main == "worker_ocr"


def test_the_handler_reports_logs_and_progress_and_returns_the_pages(monkeypatch) -> None:
    from app import ocr, worker

    monkeypatch.setattr(ocr, "STEP_SECONDS", 0)
    sent: list[tuple[str, object]] = []

    class Task:
        input = {"s3_key": "a.pdf"}
        params = {"threshold": 0.4}

        def info(self, message: str) -> None:
            sent.append(("info", message))

        def progress(self, current: int, total: int, message: str = "") -> None:
            sent.append(("progress", (current, total)))

    result = worker.ocr(Task())

    assert result["pages"] and all("bboxes" in page for page in result["pages"])
    kinds = [kind for kind, _ in sent]
    assert kinds[0] == "info" and kinds.count("progress") == len(result["pages"])
    assert sent[-1][0] == "info"
