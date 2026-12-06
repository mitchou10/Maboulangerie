import json

import httpx
import pytest
from celery import Celery

from maboulangerie_sdk import TaskClient, TaskContext, TaskError
from maboulangerie_sdk.celery import declared_tasks, task_handler


class FakeBackend:
    """Stands in for the task routes of the registry: records what the worker sends."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []
        self.refuse: dict[str, int] = {}
        self.unreachable = False
        self.task_name = "ocr"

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
                200,
                json={
                    "id": "t1",
                    "name": self.task_name,
                    "input": {"s3_key": "a"},
                    "params": {"threshold": 0.5},
                },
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

    assert (task.id, task.name) == ("t1", "ocr")
    assert (task.input, task.params) == ({"s3_key": "a"}, {"threshold": 0.5})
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

    @task_handler(app, "ocr", client=client)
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

    @task_handler(app, "ocr", client=client)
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

    @task_handler(app, "ocr", client=client)
    def handler(task: TaskContext):
        return {"bad": True}

    _run(app)

    assert backend.actions() == ["start", "complete", "logs"]
    assert backend.calls[-1][1]["entries"][0]["level"] == "error"


def test_a_worker_runs_several_tasks_and_each_gets_its_own_handler(
    client: TaskClient, backend: FakeBackend
) -> None:
    app = Celery("t", set_as_current=False)

    @task_handler(app, "ocr", client=client)
    def ocr(task: TaskContext):
        return "from ocr"

    @task_handler(app, "classify")
    def classify(task: TaskContext):
        return "from classify"

    backend.task_name = "CLASSIFY"  # matched ignoring case
    _run(app)
    backend.task_name = "ocr"
    _run(app)

    assert [body["output"] for action, body in backend.calls if action == "complete"] == [
        "from classify",
        "from ocr",
    ]


def test_a_task_without_a_handler_fails(client: TaskClient, backend: FakeBackend) -> None:
    app = Celery("t", set_as_current=False)

    @task_handler(app, "ocr", client=client)
    def ocr(task: TaskContext):
        return 1

    backend.task_name = "unknown"
    _run(app)

    assert backend.actions() == ["start", "logs", "fail"]
    assert "no handler for the task 'unknown'" in backend.calls[-1][1]["error"]


def test_the_name_defaults_to_the_function_and_a_name_cannot_be_used_twice() -> None:
    app = Celery("t", set_as_current=False)

    @task_handler(app)
    def read_invoice(task: TaskContext):
        """Reads an invoice.

        More detail."""

    assert [(t["name"], t["description"]) for t in declared_tasks(app)] == [
        ("read_invoice", "Reads an invoice.")
    ]
    with pytest.raises(ValueError, match="already registered"):
        task_handler(app, "READ_INVOICE")(lambda task: None)


def test_the_declared_tasks_carry_their_contract() -> None:
    app = Celery("t", set_as_current=False)
    schema = {"type": "object"}

    @task_handler(app, "ocr", description="Reads", input_schema=schema, output_schema=schema)
    def ocr(task: TaskContext):
        return None

    assert declared_tasks(app) == [
        {
            "name": "ocr",
            "description": "Reads",
            "input_schema": schema,
            "params_schema": None,
            "output_schema": schema,
        }
    ]


# --- the instance and the measure the worker sends ----------------------------------------------


class FakeMeasure:
    def __init__(self, payload: dict | None) -> None:
        self.payload = payload
        self.stops = 0

    def stop(self) -> dict | None:
        self.stops += 1
        return self.payload


class FakeMeter:
    def __init__(self, payload: dict | None = None) -> None:
        self.measure = FakeMeasure(payload)
        self.starts = 0

    def start(self) -> FakeMeasure:
        self.starts += 1
        return self.measure


EMISSIONS = {"energy_kwh": 0.002, "emissions_kg": 0.0001, "estimated": True}


def test_start_tells_which_instance_takes_the_task(
    client: TaskClient, backend: FakeBackend
) -> None:
    client.start("t1", "inst-1")

    assert backend.calls == [("start", {"instance_id": "inst-1"})]


def test_the_measure_goes_with_complete_and_fail_only_when_there_is_one(
    client: TaskClient, backend: FakeBackend
) -> None:
    client.complete("t1", {"a": 1}, EMISSIONS)
    client.complete("t1", {"a": 1}, None)
    client.fail("t1", "boom", EMISSIONS)
    client.fail("t1", "boom")

    assert backend.calls == [
        ("complete", {"output": {"a": 1}, "emissions": EMISSIONS}),
        ("complete", {"output": {"a": 1}}),
        ("fail", {"error": "boom", "emissions": EMISSIONS}),
        ("fail", {"error": "boom"}),
    ]


def test_run_task_sends_the_instance_and_the_measure_of_a_task_that_succeeds(
    client: TaskClient, backend: FakeBackend
) -> None:
    from maboulangerie_sdk.handlers import run_task

    meter = FakeMeter(EMISSIONS)
    run_task("t1", client, {"ocr": lambda task: "ok"}, instance_id="inst-1", meter=meter)

    assert backend.calls == [
        ("start", {"instance_id": "inst-1"}),
        ("complete", {"output": "ok", "emissions": EMISSIONS}),
    ]
    assert (meter.starts, meter.measure.stops) == (1, 1)


def test_a_task_that_fails_is_measured_too(client: TaskClient, backend: FakeBackend) -> None:
    from maboulangerie_sdk.handlers import run_task

    def boom(task):
        raise RuntimeError("boom")

    meter = FakeMeter(EMISSIONS)
    run_task("t1", client, {"ocr": boom}, meter=meter)

    assert backend.calls[-1] == ("fail", {"error": "RuntimeError: boom", "emissions": EMISSIONS})
    assert meter.measure.stops == 1


def test_nothing_measured_sends_nothing(client: TaskClient, backend: FakeBackend) -> None:
    from maboulangerie_sdk.handlers import run_task

    run_task("t1", client, {"ocr": lambda task: "ok"}, meter=FakeMeter(None))

    assert backend.calls == [("start", {}), ("complete", {"output": "ok"})]


def test_a_task_that_is_interrupted_does_not_leave_the_measure_running(
    client: TaskClient, backend: FakeBackend
) -> None:
    from maboulangerie_sdk.handlers import run_task

    def stop(task):
        raise KeyboardInterrupt

    meter = FakeMeter(EMISSIONS)
    with pytest.raises(KeyboardInterrupt):
        run_task("t1", client, {"ocr": stop}, meter=meter)

    assert meter.measure.stops == 1
    assert backend.actions() == ["start"]  # not reported as failed


def test_a_task_without_a_handler_is_not_measured(client: TaskClient, backend: FakeBackend) -> None:
    from maboulangerie_sdk.handlers import run_task

    meter = FakeMeter(EMISSIONS)
    backend.task_name = "unknown"
    run_task("t1", client, {"ocr": lambda task: 1}, meter=meter)

    assert meter.starts == 0
    assert backend.calls[-1][0] == "fail" and "emissions" not in backend.calls[-1][1]


def test_the_celery_runner_tells_the_instance_of_its_agent(
    client: TaskClient, backend: FakeBackend, monkeypatch: pytest.MonkeyPatch
) -> None:
    from maboulangerie_sdk.celery import attach_from_env

    monkeypatch.setenv("MABOULANGERIE_URL", "http://backend")
    monkeypatch.setenv("MABOULANGERIE_API_KEY", "mbk_test")
    app = Celery("t", set_as_current=False)
    agent = attach_from_env(app, service="OCR")

    @task_handler(app, "ocr", client=client)
    def handler(task: TaskContext):
        return 1

    _run(app)

    assert backend.calls[0] == ("start", {"instance_id": agent.instance_id})
