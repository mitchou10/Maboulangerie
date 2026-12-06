import json

import httpx
import pytest

from maboulangerie_sdk import ServiceAgent


class FakeBackend:
    """Stands in for the registry API: gives instance ids, records the calls it receives."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict]] = []
        self.known: set[str] = set()
        self.status_override: int | None = None
        self.body_override: dict | None = None
        self.unreachable = False
        self._next = 0

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if self.unreachable:
            raise httpx.ConnectError("down", request=request)
        body = json.loads(request.content) if request.content else {}
        self.calls.append((request.method, request.url.path, body))
        assert request.headers["X-API-Key"] == "mbk_test"
        if self.status_override:
            return httpx.Response(self.status_override, json=self.body_override)
        path = request.url.path
        if path == "/api/registry/register":
            instance_id = body.get("instance_id")
            if instance_id is None:
                self._next += 1
                instance_id = f"inst-{self._next}"
            self.known.add(instance_id)
            return httpx.Response(
                200,
                json={
                    "service": body["service"],
                    "instance_id": instance_id,
                    "heartbeat_interval_seconds": 12,
                    "alive_ttl_seconds": 36,
                },
            )
        if path == "/api/registry/heartbeat":
            if body["instance_id"] not in self.known:
                return httpx.Response(404)
            return httpx.Response(204)
        if request.method == "DELETE":
            self.known.discard(path.rsplit("/", 1)[-1])
            return httpx.Response(204)
        return httpx.Response(500)


@pytest.fixture
def backend() -> FakeBackend:
    return FakeBackend()


def make_agent(backend: FakeBackend, **kwargs) -> ServiceAgent:
    return ServiceAgent(
        service="OCR",
        queue="ocr",
        url="http://backend",
        api_key="mbk_test",
        transport=httpx.MockTransport(backend),
        **kwargs,
    )


def test_the_first_tick_registers_the_service_with_the_instance_id_it_already_has(
    backend: FakeBackend,
) -> None:
    agent = make_agent(
        backend,
        description="Texte",
        version="1.2.3",
        info={"queues": ["ocr"]},
        tasks=[{"name": "read", "input_schema": {"type": "object"}}],
    )
    # Made with the agent, not given by the backend: the processes that run the tasks (forked
    # before the worker registers) know it from the start.
    instance_id = agent.instance_id
    assert isinstance(instance_id, str) and len(instance_id) >= 32

    agent.tick()

    assert backend.calls == [
        (
            "POST",
            "/api/registry/register",
            {
                "service": "OCR",
                "queue": "ocr",
                "type": "celery",
                "description": "Texte",
                "tasks": [{"name": "read", "input_schema": {"type": "object"}}],
                "instance_id": instance_id,
                "version": "1.2.3",
                "info": {"queues": ["ocr"]},
            },
        )
    ]
    assert agent.registered
    assert agent.instance_id == instance_id  # the backend kept it
    assert agent.interval == 12  # from the backend


def test_later_ticks_heartbeat_with_the_given_id(backend: FakeBackend) -> None:
    agent = make_agent(backend)
    agent.tick()

    agent.tick()

    assert backend.calls[-1] == (
        "POST",
        "/api/registry/heartbeat",
        {"instance_id": agent.instance_id},
    )


def test_when_the_backend_forgot_it_registers_again_asking_for_the_same_id(
    backend: FakeBackend,
) -> None:
    agent = make_agent(backend)
    agent.tick()
    backend.known.clear()

    agent.tick()

    assert [path for _, path, _ in backend.calls] == [
        "/api/registry/register",
        "/api/registry/heartbeat",
        "/api/registry/register",
    ]
    assert backend.calls[-1][2]["instance_id"] == backend.calls[0][2]["instance_id"]
    assert agent.registered
    assert agent.instance_id == backend.calls[0][2]["instance_id"]


def test_an_unreachable_backend_never_raises_and_it_retries(backend: FakeBackend) -> None:
    agent = make_agent(backend)
    backend.unreachable = True

    agent.tick()
    assert not agent.registered

    backend.unreachable = False
    agent.tick()
    assert agent.registered


@pytest.mark.parametrize("status", [401, 403, 500])
def test_a_refusal_is_logged_not_raised(backend: FakeBackend, status: int, caplog) -> None:
    agent = make_agent(backend)
    backend.status_override = status

    agent.tick()

    assert not agent.registered
    assert f"HTTP {status}" in caplog.text


def test_stop_deregisters_the_instance(backend: FakeBackend) -> None:
    agent = make_agent(backend)
    agent.start()
    agent.stop()

    assert backend.calls[0][1] == "/api/registry/register"
    assert backend.calls[-1] == ("DELETE", f"/api/registry/instances/{agent.instance_id}", {})
    assert backend.known == set()


def test_start_is_safe_to_call_twice(backend: FakeBackend) -> None:
    agent = make_agent(backend)
    agent.start()
    agent.start()
    agent.stop()

    assert [c[1] for c in backend.calls].count("/api/registry/register") == 1


def test_configuration_comes_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MABOULANGERIE_URL", "http://backend/")
    monkeypatch.setenv("MABOULANGERIE_API_KEY", "mbk_test")
    monkeypatch.setenv("MABOULANGERIE_SERVICE", "Mail")
    monkeypatch.setenv("MABOULANGERIE_QUEUE", "mail")

    agent = ServiceAgent()

    assert (agent.service, agent.queue) == ("Mail", "mail")
    assert str(agent._http.base_url) == "http://backend/api/registry/"


@pytest.mark.parametrize(
    "missing",
    ["MABOULANGERIE_URL", "MABOULANGERIE_API_KEY", "MABOULANGERIE_SERVICE", "MABOULANGERIE_QUEUE"],
)
def test_url_key_service_and_queue_are_all_required(
    monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    env = {
        "MABOULANGERIE_URL": "http://backend",
        "MABOULANGERIE_API_KEY": "mbk_test",
        "MABOULANGERIE_SERVICE": "OCR",
        "MABOULANGERIE_QUEUE": "ocr",
    }
    for name, value in env.items():
        if name == missing:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)

    with pytest.raises(ValueError, match=missing):
        ServiceAgent()


def test_the_reason_of_a_refusal_is_logged(
    backend: FakeBackend, caplog: pytest.LogCaptureFixture
) -> None:
    agent = make_agent(backend)
    backend.status_override = 401
    backend.body_override = {"detail": "This is an API key, not a worker key"}

    with caplog.at_level("WARNING", logger="maboulangerie_sdk"):
        agent.tick()

    assert "HTTP 401" in caplog.text
    assert "not a worker key" in caplog.text


def test_each_agent_has_its_own_instance_id_unless_given_one(backend: FakeBackend) -> None:
    first, second = make_agent(backend), make_agent(backend)
    given = make_agent(backend, instance_id="mine")

    assert first.instance_id != second.instance_id
    assert given.instance_id == "mine"
    given.tick()
    assert backend.calls[-1][2]["instance_id"] == "mine"


def test_the_hardware_goes_with_the_info_when_registering(
    backend: FakeBackend, monkeypatch: pytest.MonkeyPatch
) -> None:
    from maboulangerie_sdk import hardware

    reads = []
    monkeypatch.setattr(
        hardware, "safe_detect", lambda: reads.append(1) or {"cpu_model": "Test CPU"}
    )
    agent = make_agent(backend, info={"concurrency": 4})

    agent.tick()
    backend.known.clear()
    agent.tick()  # heartbeat that is refused...
    agent.tick()  # ...and a second registration

    registrations = [body for _, path, body in backend.calls if path.endswith("/register")]
    assert len(registrations) == 2
    for body in registrations:
        assert body["info"] == {"hardware": {"cpu_model": "Test CPU"}, "concurrency": 4}
    assert reads == [1]  # read once, not at every registration


def test_an_info_of_the_same_name_replaces_the_hardware_that_was_read(
    backend: FakeBackend, monkeypatch: pytest.MonkeyPatch
) -> None:
    from maboulangerie_sdk import hardware

    monkeypatch.setattr(hardware, "safe_detect", lambda: {"cpu_model": "Test CPU"})
    agent = make_agent(backend, info={"hardware": {"cpu_model": "Told by the worker"}})

    agent.tick()

    assert backend.calls[-1][2]["info"] == {"hardware": {"cpu_model": "Told by the worker"}}


def test_a_hardware_that_could_not_be_read_leaves_the_info_as_it_is(backend: FakeBackend) -> None:
    agent = make_agent(backend, info={"queues": ["ocr"]})  # the conftest reads no hardware

    agent.tick()

    assert backend.calls[-1][2]["info"] == {"queues": ["ocr"]}
