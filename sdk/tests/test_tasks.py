import json

import httpx
import pytest
from celery import Celery

from maboulangerie_sdk import TaskClient, TaskContext, TaskError
from maboulangerie_sdk.celery import task_handler


class FakeBackend:
    """Stands in for the task routes of the registry: records what the worker sends."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []
        self.refuse: dict[str, int] = {}
        self.unreachable = False

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if self.unreachable:
            raise httpx.ConnectError("down", request=request)
        action = request.url.path.rsplit("/", 1)[-1]
        body = json.loads(request.content) if request.content else {}
        assert request.headers["X-API-Key"] == "mbk_test"
        self.calls.append((action, body))
        if action in self.refuse:
            return httpx.Response(self.refuse[action], json={"detail": "refused"})
        if action == "start":
            return httpx.Response(
                200, json={"id": "t1", "input": {"s3_key": "a"}, "params": {"threshold": 0.5}}
            )
        return httpx.Response(204)

    def actions(self) -> list[str]:
        return [action for action, _ in self.calls]


@pytest.fixture
def backend() -> FakeBackend:
    return FakeBackend()


@pytest.fixture
def client(backend: FakeBackend) -> TaskClient:
    return TaskClient(
        url="http://backend", api_key="mbk_test", transport=httpx.MockTransport(backend)
    )


def test_start_gives_the_data_of_the_task(client: TaskClient, backend: FakeBackend) -> None:
    task = client.start("t1")

    assert (task.id, task.input, task.params) == ("t1", {"s3_key": "a"}, {"threshold": 0.5})
    assert backend.calls == [("start", {})]


def test_logs_and_progress_are_reported(client: TaskClient, backend: FakeBackend) -> None:
    task = client.start("t1")
    backend.calls.clear()

    task.info("hello")
    task.warning("careful")
    task.progress(2, 5, "page 2/5")
    task.progress(30)
    task.progress(9, 3)  # never above 100
    task.progress(1, 0)  # no division by zero

    assert backend.calls == [
        ("logs", {"entries": [{"level": "info", "message": "hello"}]}),
        ("logs", {"entries": [{"level": "warning", "message": "careful"}]}),
        ("progress", {"progress": 40, "message": "page 2/5"}),
        ("progress", {"progress": 30, "message": ""}),
        ("progress", {"progress": 100, "message": ""}),
        ("progress", {"progress": 0, "message": ""}),
    ]


def test_reporting_never_raises_into_the_job(client: TaskClient, backend: FakeBackend) -> None:
    task = client.start("t1")
    backend.unreachable = True
    task.info("lost")
    task.progress(50)

    backend.unreachable = False
    backend.refuse = {"logs": 500, "progress": 409}
    task.info("refused")
    task.progress(60)


def test_taking_or_finishing_a_task_raises_when_refused(
    client: TaskClient, backend: FakeBackend
) -> None:
    backend.refuse = {"start": 404, "complete": 422, "fail": 409}

    with pytest.raises(TaskError, match="404"):
        client.start("t1")
    with pytest.raises(TaskError, match="422 refused"):
        client.complete("t1", {})
    with pytest.raises(TaskError, match="409"):
        client.fail("t1", "x")


def test_url_and_key_are_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MABOULANGERIE_URL", raising=False)
    monkeypatch.delenv("MABOULANGERIE_API_KEY", raising=False)
    with pytest.raises(ValueError, match="MABOULANGERIE_URL"):
        TaskClient()


# --- the Celery handler ------------------------------------------------------------------------


def _run(app: Celery, task_id: str = "t1") -> None:
    app.tasks["maboulangerie.run"](task_id)


def test_the_handler_runs_the_job_and_completes_the_task(
    client: TaskClient, backend: FakeBackend
) -> None:
    app = Celery("t", set_as_current=False)

    @task_handler(app, client=client)
    def handler(task: TaskContext):
        task.info(f"key {task.input['s3_key']}")
        task.progress(1, 2)
        return {"pages": [], "threshold": task.params["threshold"]}

    _run(app)

    assert backend.actions() == ["start", "logs", "progress", "complete"]
    assert backend.calls[-1] == ("complete", {"output": {"pages": [], "threshold": 0.5}})


def test_an_exception_fails_the_task_and_logs_the_traceback(
    client: TaskClient, backend: FakeBackend
) -> None:
    app = Celery("t", set_as_current=False)

    @task_handler(app, client=client)
    def handler(task: TaskContext):
        raise RuntimeError("boom")

    _run(app)

    assert backend.actions() == ["start", "logs", "fail"]
    assert backend.calls[1][1]["entries"][0]["level"] == "error"
    assert "RuntimeError: boom" in backend.calls[1][1]["entries"][0]["message"]
    assert backend.calls[2] == ("fail", {"error": "RuntimeError: boom"})


def test_an_output_the_backend_refuses_is_logged_not_raised(
    client: TaskClient, backend: FakeBackend
) -> None:
    app = Celery("t", set_as_current=False)
    backend.refuse = {"complete": 422}

    @task_handler(app, client=client)
    def handler(task: TaskContext):
        return {"bad": True}

    _run(app)

    assert backend.actions() == ["start", "complete", "logs"]
    assert backend.calls[-1][1]["entries"][0]["level"] == "error"
