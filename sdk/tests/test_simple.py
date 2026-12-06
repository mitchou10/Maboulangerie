import json
import threading

import httpx
import pytest

from maboulangerie_sdk import TaskClient
from maboulangerie_sdk.simple import SimpleWorker


class FakeBackend:
    """The registry and task routes a worker calls."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []
        self.task_name = "send"
        self.start_status = 200

    def __call__(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content) if request.content else {}
        self.calls.append((request.url.path, body))
        path = request.url.path
        if path == "/api/registry/register":
            return httpx.Response(
                200,
                json={
                    "service": "Mail",
                    "instance_id": "inst-1",
                    "heartbeat_interval_seconds": 60,
                    "alive_ttl_seconds": 180,
                },
            )
        if path.endswith("/start"):
            if self.start_status != 200:
                return httpx.Response(self.start_status, json={"detail": "nope"})
            return httpx.Response(
                200, json={"name": self.task_name, "input": {"to": "a@b.c"}, "params": {}}
            )
        return httpx.Response(204)

    def paths(self) -> list[str]:
        return [path for path, _ in self.calls]


class FakeMessage:
    def __init__(self) -> None:
        self.state: str | None = None

    def ack(self) -> None:
        self.state = "ack"

    def reject(self) -> None:
        self.state = "reject"

    def requeue(self) -> None:
        self.state = "requeue"


@pytest.fixture
def backend() -> FakeBackend:
    return FakeBackend()


def make_worker(backend: FakeBackend, broker: str = "memory://") -> SimpleWorker:
    transport = httpx.MockTransport(backend)
    return SimpleWorker(
        service="Mail",
        queue="mail",
        broker_url=broker,
        url="http://backend",
        api_key="mbk_test",
        transport=transport,
        client=TaskClient(url="http://backend", api_key="mbk_test", transport=transport),
        retry_delay=0,
    )


def test_it_registers_as_a_simple_service_with_the_declared_tasks(backend: FakeBackend) -> None:
    worker = make_worker(backend)

    @worker.task("send", description="Sends a mail.", input_schema={"type": "object"})
    def send(task):
        return {}

    worker.agent.tick()

    path, body = backend.calls[0]
    assert path == "/api/registry/register"
    assert (body["type"], body["queue"], body["service"]) == ("simple", "mail", "Mail")
    assert body["tasks"] == [
        {
            "name": "send",
            "description": "Sends a mail.",
            "input_schema": {"type": "object"},
            "params_schema": None,
            "output_schema": None,
        }
    ]


def test_a_message_runs_the_handler_and_reports_the_output(backend: FakeBackend) -> None:
    worker = make_worker(backend)
    seen = []

    @worker.task("send")
    def send(task):
        seen.append(task.input)
        task.info("sending")
        return {"sent": True}

    message = FakeMessage()
    worker.on_message({"task_id": "t1"}, message)

    assert seen == [{"to": "a@b.c"}]
    assert message.state == "ack"
    assert backend.paths() == [
        "/api/registry/tasks/t1/start",
        "/api/registry/tasks/t1/logs",
        "/api/registry/tasks/t1/complete",
    ]
    assert backend.calls[-1][1] == {"output": {"sent": True}}


def test_a_handler_that_raises_fails_the_task_and_the_message_is_done(
    backend: FakeBackend,
) -> None:
    worker = make_worker(backend)

    @worker.task("send")
    def send(task):
        raise RuntimeError("smtp down")

    message = FakeMessage()
    worker.on_message({"task_id": "t1"}, message)

    assert message.state == "ack"
    assert backend.calls[-1] == (
        "/api/registry/tasks/t1/fail",
        {"error": "RuntimeError: smtp down"},
    )


def test_a_task_the_worker_has_no_handler_for_is_failed(backend: FakeBackend) -> None:
    worker = make_worker(backend)
    backend.task_name = "unknown"

    message = FakeMessage()
    worker.on_message({"task_id": "t1"}, message)

    assert message.state == "ack"
    assert "no handler" in backend.calls[-1][1]["error"]


@pytest.mark.parametrize("body", [{}, {"task_id": ""}, {"task_id": 3}, "text", None])
def test_a_message_without_a_task_id_is_thrown_away(backend: FakeBackend, body) -> None:
    worker = make_worker(backend)
    message = FakeMessage()

    worker.on_message(body, message)

    assert message.state == "reject"
    assert backend.calls == []


def test_a_task_the_backend_refuses_is_dropped_not_retried(backend: FakeBackend) -> None:
    worker = make_worker(backend)
    backend.start_status = 409  # already taken or finished
    message = FakeMessage()

    worker.on_message({"task_id": "t1"}, message)

    assert message.state == "reject"


def test_a_backend_that_fails_gives_the_task_back_to_the_queue(backend: FakeBackend) -> None:
    worker = make_worker(backend)
    backend.start_status = 503
    message = FakeMessage()

    worker.on_message({"task_id": "t1"}, message)

    assert message.state == "requeue"


def test_it_consumes_the_queue_of_its_broker_until_stopped(backend: FakeBackend) -> None:
    worker = make_worker(backend)
    done = threading.Event()

    @worker.task("send")
    def send(task):
        done.set()
        return {"sent": True}

    thread = threading.Thread(target=worker.run, daemon=True)
    thread.start()
    try:
        # The backend publishes like this (app.core.task_dispatch).
        from kombu import Queue

        with worker.connection.clone() as connection:
            connection.Producer().publish(
                {"task_id": "t9"},
                routing_key="mail",
                declare=[Queue("mail", durable=True)],
            )
        assert done.wait(10), "the task was not run"
    finally:
        worker.stop()
        thread.join(10)

    assert not thread.is_alive()
    assert "/api/registry/tasks/t9/complete" in backend.paths()
    # It deregisters on the way out.
    assert backend.calls[-1][0] == "/api/registry/instances/inst-1"


def test_a_broker_url_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MABOULANGERIE_BROKER_URL", raising=False)

    with pytest.raises(ValueError, match="MABOULANGERIE_BROKER_URL"):
        SimpleWorker(service="Mail", queue="mail", url="http://b", api_key="mbk_x")


def test_two_handlers_cannot_share_a_name(backend: FakeBackend) -> None:
    worker = make_worker(backend)
    worker.task("send")(lambda task: None)

    with pytest.raises(ValueError, match="already registered"):
        worker.task("SEND")(lambda task: None)


def test_the_instance_is_told_at_the_start_of_the_task_and_the_concurrency_at_registration(
    backend: FakeBackend,
) -> None:
    worker = make_worker(backend)

    @worker.task("send")
    def send(task):
        return {"sent": True}

    worker.agent._register()
    worker.on_message({"task_id": "t1"}, FakeMessage())

    register = next(body for path, body in backend.calls if path == "/api/registry/register")
    assert register["info"]["concurrency"] == 1
    start = next(body for path, body in backend.calls if path.endswith("/start"))
    assert start == {"instance_id": worker.agent.instance_id}
