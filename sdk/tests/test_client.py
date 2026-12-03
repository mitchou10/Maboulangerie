"""Both clients against a simulated backend: the same tests, run once for each."""

import asyncio
import inspect

import httpx
import pytest

from maboulangerie_sdk import client as client_module
from maboulangerie_sdk.client import (
    AsyncMaboulangerieClient,
    AuthenticationError,
    BackendUnreachableError,
    InvalidInputError,
    MaboulangerieClient,
    QueueUnavailableError,
    ServiceNotFoundError,
    ServiceWithoutQueueError,
    TaskFailedError,
    TaskNotFoundError,
    TaskTimeoutError,
)

SERVICE_ID = "11111111-1111-1111-1111-111111111111"
TASK_ID = "22222222-2222-2222-2222-222222222222"


def task_body(status="pending", **extra):
    return {
        "id": TASK_ID,
        "service_id": SERVICE_ID,
        "service_name": "OCR",
        "task_name": "ocr",
        "status": status,
        "progress": 0,
        "progress_message": None,
        "error": None,
        "created_at": "2026-01-01T10:00:00Z",
        "started_at": None,
        "finished_at": None,
        "input": {"s3_key": "a"},
        "params": {},
        "output": None,
        **extra,
    }


SERVICE_BODY = {
    "id": SERVICE_ID,
    "name": "OCR",
    "description": "Text",
    "type": "celery",
    "status": "healthy",
    "groups": [],
    "tasks": [{"name": "ocr", "description": "", "input_schema": {"type": "object"}}],
}


class FakeBackend:
    """Answers like the API; `states` are the successive answers of GET /api/tasks/{id}."""

    def __init__(self):
        self.calls: list[tuple[str, str]] = []
        self.created: list[dict] = []
        self.states = [task_body("succeeded", output={"bboxes": [1]})]
        self.create_response = httpx.Response(202, json=task_body())
        self.failures: list[httpx.Response | Exception] = []  # served first, one per request

    def __call__(self, request: httpx.Request) -> httpx.Response:
        assert request.headers["X-API-Key"] == "mbc_test"
        self.calls.append((request.method, request.url.path))
        if self.failures:
            failure = self.failures.pop(0)
            if isinstance(failure, Exception):
                raise failure
            return failure
        path = request.url.path
        if request.method == "POST":
            self.created.append(__import__("json").loads(request.content))
            return self.create_response
        if path == "/api/services/mine":
            return httpx.Response(200, json={"items": [SERVICE_BODY], "total": 1})
        if path == f"/api/services/mine/{SERVICE_ID}":
            return httpx.Response(200, json=SERVICE_BODY)
        if path == f"/api/tasks/{TASK_ID}":
            state = self.states.pop(0) if len(self.states) > 1 else self.states[0]
            return httpx.Response(200, json=state)
        if path == f"/api/tasks/{TASK_ID}/logs":
            line = {"id": 1, "level": "info", "message": "hi", "created_at": "2026-01-01T10:00:00Z"}
            return httpx.Response(200, json={"items": [line], "total": 1})
        if path == "/api/tasks":
            return httpx.Response(200, json={"items": [task_body()], "total": 1})
        return httpx.Response(404, json={"detail": "nope"})


class Driver:
    """Calls the methods of a client the same way whichever flavour it is."""

    def __init__(self, backend: FakeBackend, is_async: bool):
        self.is_async = is_async
        if is_async:
            self.client = AsyncMaboulangerieClient(
                "http://backend", "mbc_test", transport=httpx.MockTransport(backend)
            )
        else:
            self.client = MaboulangerieClient(
                "http://backend", "mbc_test", transport=httpx.MockTransport(backend)
            )

    def __getattr__(self, name):
        method = getattr(self.client, name)
        if not self.is_async:
            return method

        def call(*args, **kwargs):
            return asyncio.run(method(*args, **kwargs))

        return call


@pytest.fixture
def sleeps(monkeypatch):
    slept: list[float] = []

    async def fake_async(seconds):
        slept.append(seconds)

    monkeypatch.setattr(client_module.time, "sleep", slept.append)
    monkeypatch.setattr(client_module.asyncio, "sleep", fake_async)
    return slept


@pytest.fixture
def backend():
    return FakeBackend()


@pytest.fixture(params=[False, True], ids=["sync", "async"])
def api(request, backend, sleeps):
    return Driver(backend, request.param)


def test_both_clients_have_the_same_public_methods():
    def methods(cls):
        return {
            name: list(inspect.signature(member).parameters)
            for name, member in inspect.getmembers(cls, inspect.isfunction)
            if not name.startswith("_")
        }

    assert methods(MaboulangerieClient) == methods(AsyncMaboulangerieClient)


def test_configuration_comes_from_the_environment(monkeypatch):
    monkeypatch.setenv("MABOULANGERIE_URL", "http://env/")
    monkeypatch.setenv("MABOULANGERIE_CLIENT_API_KEY", "mbc_env")
    with MaboulangerieClient() as client:
        assert str(client._http.base_url) == "http://env"
        assert client._http.headers["X-API-Key"] == "mbc_env"


def test_configuration_is_required(monkeypatch):
    monkeypatch.delenv("MABOULANGERIE_URL", raising=False)
    monkeypatch.delenv("MABOULANGERIE_CLIENT_API_KEY", raising=False)
    with pytest.raises(ValueError):
        MaboulangerieClient()


def test_run_creates_waits_and_returns_the_output(api, backend):
    backend.states = [task_body("pending"), task_body("running"), *backend.states]
    result = api.run("OCR", "ocr", {"s3_key": "a"}, {"threshold": 0.5})
    assert result == {"bboxes": [1]}
    assert backend.created == [{"input": {"s3_key": "a"}, "params": {"threshold": 0.5}}]
    assert ("POST", f"/api/services/{SERVICE_ID}/tasks/ocr") in backend.calls


def test_a_name_is_resolved_once(api, backend):
    api.run_task("ocr", "ocr", {})
    api.run_task("OCR", "ocr", {})
    assert backend.calls.count(("GET", "/api/services/mine")) == 1


def test_get_service_by_name_and_by_id(api):
    assert api.get_service("ocr").tasks[0].name == "ocr"
    assert api.get_service(SERVICE_ID).id == SERVICE_ID


def test_unknown_service_name(api):
    with pytest.raises(ServiceNotFoundError):
        api.get_service("nothing")


def test_run_task_does_not_wait(api, backend):
    task = api.run_task(SERVICE_ID, "ocr", {})
    assert task.status == "pending" and not task.done
    assert ("GET", f"/api/tasks/{TASK_ID}") not in backend.calls


def test_wait_polls_with_a_growing_interval(api, backend, sleeps):
    backend.states = [task_body("pending")] * 9 + [task_body("succeeded")]
    assert api.wait(TASK_ID).status == "succeeded"
    assert sleeps == sorted(sleeps) and sleeps[0] == 0.5
    assert sleeps[-1] == 5.0 and len(sleeps) == 9


def test_a_failed_task_raises_with_its_message(api, backend):
    backend.states = [task_body("failed", error="boom")]
    with pytest.raises(TaskFailedError, match="boom") as raised:
        api.run(SERVICE_ID, "ocr", {})
    assert raised.value.task.id == TASK_ID


def test_wait_times_out_and_the_task_stays_readable(api, backend, monkeypatch):
    clock = iter(range(0, 1000, 20))
    monkeypatch.setattr(client_module.time, "monotonic", lambda: next(clock))
    backend.states = [task_body("running")]
    with pytest.raises(TaskTimeoutError) as raised:
        api.run(SERVICE_ID, "ocr", {}, timeout=30)
    assert raised.value.task.id == TASK_ID
    assert api.get_task(raised.value.task.id).status == "running"


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (401, AuthenticationError),
        (404, TaskNotFoundError),
        (409, ServiceWithoutQueueError),
        (422, InvalidInputError),
        (503, QueueUnavailableError),
    ],
)
def test_each_refusal_has_its_type(api, backend, status, error):
    backend.create_response = httpx.Response(status, json={"detail": "why"})
    with pytest.raises(error, match="why") as raised:
        api.run_task(SERVICE_ID, "ocr", {})
    assert raised.value.status_code == status


def test_unknown_task_id(api, backend):
    backend.states = [None]
    backend.failures = [httpx.Response(404, json={"detail": "Task not found"})]
    with pytest.raises(TaskNotFoundError):
        api.get_task("x")


def test_reads_are_retried(api, backend):
    backend.failures = [httpx.ConnectError("down"), httpx.Response(502)]
    assert api.get_task(TASK_ID).status == "succeeded"
    assert len(backend.calls) == 3


def test_reads_give_up_after_a_few_attempts(api, backend):
    backend.failures = [httpx.ConnectError("down")] * 3
    with pytest.raises(BackendUnreachableError):
        api.get_task(TASK_ID)
    assert len(backend.calls) == 3


def test_the_creation_is_never_retried(api, backend):
    backend.failures = [httpx.Response(503, json={"detail": "queue"})]
    with pytest.raises(QueueUnavailableError):
        api.run_task(SERVICE_ID, "ocr", {})
    assert len(backend.created) == 0 and backend.calls == [
        ("POST", f"/api/services/{SERVICE_ID}/tasks/ocr")
    ]

    backend.failures = [httpx.ConnectError("down")]
    with pytest.raises(BackendUnreachableError):
        api.run_task(SERVICE_ID, "ocr", {})
    assert len(backend.calls) == 2


def test_logs_and_listing(api):
    assert api.get_logs(TASK_ID)[0].message == "hi"
    tasks = api.list_tasks(service=SERVICE_ID, status="pending")
    assert tasks[0].id == TASK_ID
