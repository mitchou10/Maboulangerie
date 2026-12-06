import uuid

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security.factory import get_current_user
from app.core.task_dispatch import get_task_dispatcher
from app.main import app
from tests.helpers import sign_in_as

pytestmark = pytest.mark.anyio

ADMIN = "platform-admin@example.com"
INPUT = {
    "type": "object",
    "properties": {"s3_key": {"type": "string", "minLength": 1}},
    "required": ["s3_key"],
}
PARAMS = {
    "type": "object",
    "properties": {"threshold": {"type": "number", "minimum": 0, "maximum": 1}},
}
OUTPUT = {
    "type": "object",
    "properties": {"pages": {"type": "array"}},
    "required": ["pages"],
}


class FakeDispatcher:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []
        self.types: list[str] = []
        self.broken = False

    async def send(self, task_id: str, queue: str, service_type: str = "celery") -> None:
        if self.broken:
            raise ConnectionError("broker down")
        self.sent.append((task_id, queue))
        self.types.append(service_type)


@pytest.fixture
def dispatcher():
    fake = FakeDispatcher()
    app.dependency_overrides[get_task_dispatcher] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_task_dispatcher, None)


def _email(label: str) -> str:
    return f"{label}-{uuid.uuid4()}@example.com"


async def _worker_key(client: httpx.AsyncClient) -> dict[str, str]:
    sign_in_as(ADMIN, is_admin=True)
    key = (await client.post("/api/admin/worker-keys", json={})).json()["key"]
    return {"X-API-Key": key}


async def _service(client: httpx.AsyncClient, *, schemas: bool = True) -> dict:
    """A service that a worker registered, with the contract of the OCR."""
    headers = await _worker_key(client)
    name = f"svc-{uuid.uuid4()}"
    body: dict = {"service": name, "queue": f"q-{uuid.uuid4()}"}
    contract = {"input_schema": INPUT, "params_schema": PARAMS, "output_schema": OUTPUT}
    body["tasks"] = [{"name": "read", **(contract if schemas else {})}, {"name": "classify"}]
    assert (
        await client.post("/api/registry/register", json=body, headers=headers)
    ).status_code == 200
    return {**await _listed(client, name), "headers": headers}


async def _listed(client: httpx.AsyncClient, name: str) -> dict:
    """The service called `name` in the administration. The database of the tests keeps what earlier
    tests registered, and the list is sorted by name (random here): look through every page."""
    offset = 0
    while True:
        page = (
            await client.get("/api/admin/services", params={"limit": 100, "offset": offset})
        ).json()
        found = [s for s in page["items"] if s["name"] == name]
        if found:
            return found[0]
        offset += 100
        assert offset < page["total"], f"{name} is not listed"


async def _member_of_a_group_with(client: httpx.AsyncClient, service: dict) -> str:
    baker = _email("baker")
    sign_in_as(ADMIN, is_admin=True)
    group = (await client.post("/api/groups", json={"name": f"Group {uuid.uuid4()}"})).json()
    await client.post(f"/api/groups/{group['id']}/members", json={"email": baker, "role": "member"})
    await client.put(f"/api/groups/{group['id']}/services/{service['id']}")
    return baker


async def _create(
    client: httpx.AsyncClient, service: dict, name: str = "read", **body
) -> httpx.Response:
    payload = {"input": {"s3_key": "scans/a.pdf"}, "params": {"threshold": 0.5}, **body}
    return await client.post(f"/api/services/{service['id']}/tasks/{name}", json=payload)


# --- creating ---------------------------------------------------------------------------------


async def test_a_member_creates_a_task_that_is_handed_to_the_services_queue(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    baker = await _member_of_a_group_with(client, service)

    sign_in_as(baker, is_admin=False)
    response = await _create(client, service)

    assert response.status_code == 202
    task = response.json()
    assert (task["status"], task["progress"]) == ("pending", 0)
    assert (task["service_name"], task["task_name"]) == (service["name"], "read")
    assert task["input"] == {"s3_key": "scans/a.pdf"}
    assert (task["started_at"], task["finished_at"]) == (None, None)
    assert task["created_at"] is not None
    # Only the id goes on the queue: never the data.
    assert dispatcher.sent == [(task["id"], service["queue"])]


async def test_only_who_may_use_the_service_can_create_a_task(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    sign_in_as(_email("outsider"), is_admin=False)

    assert (await _create(client, service)).status_code == 404
    assert dispatcher.sent == []


async def test_input_and_params_must_match_the_declared_schemas(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    sign_in_as(ADMIN, is_admin=True)

    bad_input = await _create(client, service, input={"s3_key": ""})
    bad_params = await _create(client, service, params={"threshold": 3})
    assert (bad_input.status_code, bad_params.status_code) == (422, 422)
    assert "s3_key" in bad_input.json()["detail"]
    assert "params" in bad_params.json()["detail"]
    assert dispatcher.sent == []


async def test_a_task_the_service_did_not_declare_is_unknown(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    sign_in_as(ADMIN, is_admin=True)

    assert (await _create(client, service, "nope")).status_code == 404
    assert dispatcher.sent == []
    # The name is matched ignoring case, and the stored name is the declared one.
    created = await _create(client, service, "READ")
    assert (created.status_code, created.json()["task_name"]) == (202, "read")


async def test_each_task_has_its_own_contract(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    sign_in_as(ADMIN, is_admin=True)

    # "read" needs an s3_key; "classify" declared nothing, so it takes anything.
    assert (await _create(client, service, "read", input={})).status_code == 422
    assert (await _create(client, service, "classify", input={})).status_code == 202


async def test_a_service_without_schemas_takes_anything(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client, schemas=False)
    sign_in_as(ADMIN, is_admin=True)
    assert (await _create(client, service, input={"whatever": [1]})).status_code == 202


async def test_a_task_the_broker_refuses_is_marked_failed(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    sign_in_as(_email("admin"), is_admin=True)  # a fresh person: their list holds only this task
    dispatcher.broken = True

    assert (await _create(client, service)).status_code == 503
    tasks = (await client.get("/api/tasks")).json()["items"]
    assert [t["status"] for t in tasks] == ["failed"]
    assert tasks[0]["finished_at"] is not None


# --- a worker runs it -------------------------------------------------------------------------


async def _task(client: httpx.AsyncClient, service: dict) -> dict:
    sign_in_as(ADMIN, is_admin=True)
    return (await _create(client, service)).json()


async def test_a_worker_takes_the_task_reports_and_completes_it(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    task = await _task(client, service)
    base, headers = f"/api/registry/tasks/{task['id']}", service["headers"]

    started = await client.post(f"{base}/start", headers=headers)
    assert started.status_code == 200
    assert started.json()["name"] == "read"  # the worker picks the handler of that name
    assert started.json()["input"] == {"s3_key": "scans/a.pdf"}
    assert started.json()["params"] == {"threshold": 0.5}

    logs = {
        "entries": [{"level": "info", "message": "page 1"}, {"level": "warning", "message": "blur"}]
    }
    assert (await client.post(f"{base}/logs", json=logs, headers=headers)).status_code == 204
    progress = {"progress": 40, "message": "page 1/3"}
    assert (
        await client.post(f"{base}/progress", json=progress, headers=headers)
    ).status_code == 204

    sign_in_as(ADMIN, is_admin=True)
    running = (await client.get(f"/api/tasks/{task['id']}")).json()
    assert (running["status"], running["progress"]) == ("running", 40)
    assert running["progress_message"] == "page 1/3"
    assert running["started_at"] is not None and running["finished_at"] is None

    output = {"pages": [{"page": 1, "bboxes": []}]}
    done = await client.post(f"{base}/complete", json={"output": output}, headers=headers)
    assert done.status_code == 204

    sign_in_as(ADMIN, is_admin=True)
    finished = (await client.get(f"/api/tasks/{task['id']}")).json()
    assert (finished["status"], finished["progress"]) == ("succeeded", 100)
    assert finished["output"] == output
    assert finished["finished_at"] >= finished["started_at"] >= finished["created_at"]

    page = (await client.get(f"/api/tasks/{task['id']}/logs")).json()
    assert [(log["level"], log["message"]) for log in page["items"]] == [
        ("info", "page 1"),
        ("warning", "blur"),
    ]


async def test_an_output_off_contract_fails_the_task(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    task = await _task(client, service)
    base, headers = f"/api/registry/tasks/{task['id']}", service["headers"]
    await client.post(f"{base}/start", headers=headers)

    response = await client.post(f"{base}/complete", json={"output": {"nope": 1}}, headers=headers)
    assert response.status_code == 422

    sign_in_as(ADMIN, is_admin=True)
    body = (await client.get(f"/api/tasks/{task['id']}")).json()
    assert body["status"] == "failed"
    assert "output" in body["error"]
    assert body["output"] is None


async def test_a_worker_can_fail_a_task_and_a_finished_task_is_closed(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    task = await _task(client, service)
    base, headers = f"/api/registry/tasks/{task['id']}", service["headers"]
    await client.post(f"{base}/start", headers=headers)

    assert (
        await client.post(f"{base}/fail", json={"error": "boom"}, headers=headers)
    ).status_code == 204
    for action, body in (
        ("start", None),
        ("progress", {"progress": 10}),
        ("complete", {"output": {"pages": []}}),
        ("fail", {"error": "again"}),
    ):
        again = await client.post(f"{base}/{action}", json=body, headers=headers)
        assert again.status_code == 409, action
    # A last log line is still accepted.
    last = {"entries": [{"message": "cleanup"}]}
    assert (await client.post(f"{base}/logs", json=last, headers=headers)).status_code == 204

    sign_in_as(ADMIN, is_admin=True)
    assert (await client.get(f"/api/tasks/{task['id']}")).json()["error"] == "boom"


async def test_starting_twice_while_running_gives_the_data_again(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    task = await _task(client, service)
    url = f"/api/registry/tasks/{task['id']}/start"
    first = await client.post(url, headers=service["headers"])
    second = await client.post(url, headers=service["headers"])
    assert (first.status_code, second.status_code) == (200, 200)
    assert second.json()["input"] == first.json()["input"]


async def test_a_key_limited_to_another_service_cannot_touch_the_task(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    task = await _task(client, service)
    sign_in_as(ADMIN, is_admin=True)
    other = (
        await client.post("/api/admin/worker-keys", json={"service_name": "someone-else"})
    ).json()

    response = await client.post(
        f"/api/registry/tasks/{task['id']}/start", headers={"X-API-Key": other["key"]}
    )
    assert response.status_code == 404
    assert (await client.post(f"/api/registry/tasks/{task['id']}/start")).status_code == 401
    assert (
        await client.post(f"/api/registry/tasks/{uuid.uuid4()}/start", headers=service["headers"])
    ).status_code == 404


async def test_progress_must_be_a_percentage(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    task = await _task(client, service)
    response = await client.post(
        f"/api/registry/tasks/{task['id']}/progress",
        json={"progress": 101},
        headers=service["headers"],
    )
    assert response.status_code == 422


# --- who sees what ----------------------------------------------------------------------------


async def test_people_see_only_their_own_tasks(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    baker = await _member_of_a_group_with(client, service)
    sign_in_as(baker, is_admin=False)
    mine = (await _create(client, service)).json()

    other = await _member_of_a_group_with(client, service)
    sign_in_as(other, is_admin=False)
    assert (await client.get("/api/tasks")).json()["total"] == 0
    assert (await client.get(f"/api/tasks/{mine['id']}")).status_code == 404
    assert (await client.get(f"/api/tasks/{mine['id']}/logs")).status_code == 404

    sign_in_as(baker, is_admin=False)
    listed = (await client.get("/api/tasks")).json()
    assert [t["id"] for t in listed["items"]] == [mine["id"]]
    assert "input" not in listed["items"][0]  # a list shows the state, not the data

    sign_in_as(ADMIN, is_admin=True)
    assert (await client.get(f"/api/tasks/{mine['id']}")).status_code == 200


async def test_tasks_can_be_filtered_and_are_paginated_newest_first(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    admin = _email("admin")  # a fresh person: their list holds only these tasks
    sign_in_as(admin, is_admin=True)
    ids = [(await _create(client, service)).json()["id"] for _ in range(3)]
    base, headers = f"/api/registry/tasks/{ids[0]}", service["headers"]
    await client.post(f"{base}/start", headers=headers)
    sign_in_as(admin, is_admin=True)

    page = (await client.get("/api/tasks", params={"limit": 2, "service_id": service["id"]})).json()
    assert (page["total"], [t["id"] for t in page["items"]]) == (3, [ids[2], ids[1]])
    running = (await client.get("/api/tasks", params={"status": "running"})).json()
    assert [t["id"] for t in running["items"]] == [ids[0]]
    assert (await client.get("/api/tasks", params={"status": "bogus"})).status_code == 422


async def test_a_group_key_creates_and_sees_the_groups_tasks(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    sign_in_as(ADMIN, is_admin=True)
    group = (await client.post("/api/groups", json={"name": f"Group {uuid.uuid4()}"})).json()
    await client.put(f"/api/groups/{group['id']}/services/{service['id']}")
    key = (await client.post(f"/api/groups/{group['id']}/api-keys", json={})).json()["key"]

    app.dependency_overrides.pop(get_current_user, None)
    headers = {"X-API-Key": key}
    created = await client.post(
        f"/api/services/{service['id']}/tasks/read",
        json={"input": {"s3_key": "k"}},
        headers=headers,
    )
    assert created.status_code == 202
    listed = (await client.get("/api/tasks", headers=headers)).json()
    assert [t["id"] for t in listed["items"]] == [created.json()["id"]]
    assert (
        await client.get(f"/api/tasks/{created.json()['id']}", headers=headers)
    ).status_code == 200


# --- encryption -------------------------------------------------------------------------------


async def test_what_a_task_carries_is_encrypted_in_the_database(
    client: httpx.AsyncClient, session: AsyncSession, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    task = await _task(client, service)
    base, headers = f"/api/registry/tasks/{task['id']}", service["headers"]
    await client.post(f"{base}/start", headers=headers)
    await client.post(
        f"{base}/logs", json={"entries": [{"message": "secret log line"}]}, headers=headers
    )
    await client.post(
        f"{base}/progress", json={"progress": 5, "message": "secret step"}, headers=headers
    )
    await client.post(
        f"{base}/complete", json={"output": {"pages": [{"text": "secret output"}]}}, headers=headers
    )

    row = (
        await session.execute(
            text("select input, params, output, progress_message from tasks where id = :id"),
            {"id": task["id"]},
        )
    ).one()
    log = (
        await session.execute(
            text("select message from task_logs where task_id = :id"), {"id": task["id"]}
        )
    ).scalar_one()
    for stored in (*row, log):
        assert stored.startswith("enc:v1:")
        assert "secret" not in stored and "scans/a.pdf" not in stored


# --- the dashboard ----------------------------------------------------------------------------


async def _finish(client: httpx.AsyncClient, service: dict, task: dict, how: str) -> None:
    base, headers = f"/api/registry/tasks/{task['id']}", service["headers"]
    if how == "pending":
        return
    await client.post(f"{base}/start", headers=headers)
    if how == "succeeded":
        await client.post(f"{base}/complete", json={"output": {"pages": []}}, headers=headers)
    elif how == "failed":
        await client.post(f"{base}/fail", json={"error": "boom"}, headers=headers)


async def _tasks_in_states(client: httpx.AsyncClient, service: dict, person: str, *states: str):
    created = []
    for state in states:
        sign_in_as(person, is_admin=True)
        task = (await _create(client, service)).json()
        await _finish(client, service, task, state)
        created.append(task)
    sign_in_as(person, is_admin=True)
    return created


async def test_the_dashboard_of_someone_with_no_task_is_empty(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    sign_in_as(_email("nobody"), is_admin=False)
    stats = (await client.get("/api/tasks/stats", params={"days": 5})).json()

    assert stats["total"] == 0
    assert stats["by_status"] == {"pending": 0, "running": 0, "succeeded": 0, "failed": 0}
    assert (stats["success_rate"], stats["average_duration_seconds"]) == (None, None)
    assert len(stats["timeline"]) == 5
    assert all(day["total"] == 0 for day in stats["timeline"])
    assert (stats["services"], stats["recent_failures"]) == ([], [])


async def test_the_dashboard_counts_states_rate_services_and_failures(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    person = _email("admin")
    _, failed, *_ = await _tasks_in_states(
        client, service, person, "succeeded", "failed", "running", "pending"
    )

    stats = (await client.get("/api/tasks/stats")).json()

    assert stats["total"] == 4
    assert stats["by_status"] == {"pending": 1, "running": 1, "succeeded": 1, "failed": 1}
    assert stats["success_rate"] == 0.5  # finished tasks only
    assert stats["average_duration_seconds"] is not None
    [row] = stats["services"]
    assert (row["service_name"], row["total"], row["running"], row["failed"]) == (
        service["name"],
        4,
        1,
        1,
    )
    # The same, task by task: what was used, how often it failed.
    [kind] = stats["tasks"]
    assert (kind["service_name"], kind["task_name"]) == (service["name"], "read")
    assert (kind["total"], kind["succeeded"], kind["failed"], kind["in_progress"]) == (4, 1, 1, 2)
    assert kind["error_rate"] == 0.5
    assert kind["average_duration_seconds"] is not None
    assert kind["max_duration_seconds"] >= kind["average_duration_seconds"]
    assert row["succeeded"] == 1 and row["p95_duration_seconds"] is not None
    assert [t["id"] for t in stats["recent_failures"]] == [failed["id"]]
    assert stats["recent_failures"][0]["error"] == "boom"
    # Today, and only today, has activity.
    assert [d["total"] for d in stats["timeline"]] == [0] * 6 + [4]
    assert (stats["timeline"][-1]["succeeded"], stats["timeline"][-1]["failed"]) == (1, 1)


async def test_the_dashboard_durations(
    client: httpx.AsyncClient, session: AsyncSession, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    person = _email("admin")
    tasks = await _tasks_in_states(client, service, person, "succeeded", "succeeded")
    for task, seconds in zip(tasks, (2, 4), strict=True):
        await session.execute(
            text(
                "update tasks set started_at = now() - make_interval(secs => :s + 10), "
                "finished_at = now() - interval '10 seconds' where id = :id"
            ),
            {"s": seconds, "id": task["id"]},
        )
    await session.commit()

    stats = (await client.get("/api/tasks/stats")).json()

    assert stats["average_duration_seconds"] == pytest.approx(3, abs=0.01)
    assert stats["p95_duration_seconds"] == pytest.approx(3.9, abs=0.01)
    assert stats["services"][0]["average_duration_seconds"] == pytest.approx(3, abs=0.01)


async def test_the_dashboard_covers_the_asked_period_day_by_day(
    client: httpx.AsyncClient, session: AsyncSession, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    person = _email("admin")
    recent, old, ancient = await _tasks_in_states(
        client, service, person, "succeeded", "failed", "succeeded"
    )
    for task, days_ago in ((recent, 0), (old, 2), (ancient, 30)):
        await session.execute(
            text("update tasks set created_at = now() - make_interval(days => :d) where id = :id"),
            {"d": days_ago, "id": task["id"]},
        )
    await session.commit()

    week = (await client.get("/api/tasks/stats", params={"days": 7})).json()
    month = (await client.get("/api/tasks/stats", params={"days": 60})).json()

    assert week["total"] == 2  # the one from 30 days ago is out of the period
    assert [d["total"] for d in week["timeline"]] == [0, 0, 0, 0, 1, 0, 1]
    assert [d["failed"] for d in week["timeline"]][4] == 1
    assert month["total"] == 3 and len(month["timeline"]) == 60
    assert [d["day"] for d in week["timeline"]] == sorted(d["day"] for d in week["timeline"])


async def test_each_person_sees_only_their_own_tasks_unless_admin_asks_for_all(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    mine, other = _email("admin"), _email("admin")
    await _tasks_in_states(client, service, other, "succeeded", "succeeded")
    await _tasks_in_states(client, service, mine, "failed")

    assert (await client.get("/api/tasks/stats")).json()["total"] == 1
    everyone = (await client.get("/api/tasks/stats", params={"scope": "all"})).json()
    assert everyone["total"] >= 3

    baker = _email("baker")
    sign_in_as(baker, is_admin=False)
    assert (await client.get("/api/tasks/stats", params={"scope": "all"})).status_code == 403
    assert (await client.get("/api/tasks/stats")).json()["total"] == 0


async def test_the_dashboard_period_is_bounded(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    sign_in_as(_email("baker"), is_admin=False)
    for days in (0, 91):
        assert (await client.get("/api/tasks/stats", params={"days": days})).status_code == 422
    assert (await client.get("/api/tasks/stats", params={"scope": "bogus"})).status_code == 422


async def test_the_dashboard_tells_the_tasks_of_a_service_apart(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    person = _email("admin")
    sign_in_as(person, is_admin=True)
    for name, state in (("read", "succeeded"), ("read", "failed"), ("classify", "succeeded")):
        task = (await _create(client, service, name)).json()
        await _finish(client, service, task, state)
        sign_in_as(person, is_admin=True)

    stats = (await client.get("/api/tasks/stats")).json()

    by_name = {k["task_name"]: k for k in stats["tasks"]}
    assert (by_name["read"]["total"], by_name["read"]["failed"]) == (2, 1)
    assert (by_name["classify"]["total"], by_name["classify"]["error_rate"]) == (1, 0.0)
    assert [k["task_name"] for k in stats["tasks"]] == ["read", "classify"]  # most used first
    assert stats["services"][0]["total"] == 3  # the service adds its tasks up


async def test_an_admin_lists_the_tasks_of_a_service_whoever_asked(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    other = await _service(client)
    first, second = _email("admin"), _email("admin")
    await _tasks_in_states(client, service, first, "succeeded")
    mine = await _tasks_in_states(client, service, second, "failed")
    sign_in_as(second, is_admin=True)
    await _create(client, service, "classify")
    await _create(client, other)

    sign_in_as(second, is_admin=True)
    own = (await client.get("/api/tasks", params={"service_id": service["id"]})).json()
    everyone = (
        await client.get("/api/tasks", params={"service_id": service["id"], "scope": "all"})
    ).json()
    assert own["total"] == 2  # the ones this admin asked for
    assert everyone["total"] == 3  # plus the other admin's
    assert all(t["service_id"] == service["id"] for t in everyone["items"])
    assert "input" not in everyone["items"][0]

    by_task = (
        await client.get(
            "/api/tasks",
            params={"service_id": service["id"], "scope": "all", "task_name": "CLASSIFY"},
        )
    ).json()
    assert [t["task_name"] for t in by_task["items"]] == ["classify"]
    failed = (
        await client.get(
            "/api/tasks", params={"service_id": service["id"], "scope": "all", "status": "failed"}
        )
    ).json()
    assert [t["id"] for t in failed["items"]] == [mine[0]["id"]]


async def test_only_an_admin_can_list_everyones_tasks(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    sign_in_as(_email("baker"), is_admin=False)
    assert (await client.get("/api/tasks", params={"scope": "all"})).status_code == 403
    assert (await client.get("/api/tasks", params={"scope": "bogus"})).status_code == 422


async def test_the_type_of_the_service_goes_with_the_task_to_the_dispatcher(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    headers = await _worker_key(client)
    name = f"svc-{uuid.uuid4()}"
    body = {
        "service": name,
        "queue": f"q-{uuid.uuid4()}",
        "type": "simple",
        "tasks": [{"name": "read"}],
    }
    await client.post("/api/registry/register", json=body, headers=headers)
    service = await _listed(client, name)

    response = await _create(client, service, input={}, params={})

    assert response.status_code == 202
    assert dispatcher.types == ["simple"]


async def test_a_simple_task_is_published_as_its_id_on_the_queue_of_the_broker(monkeypatch) -> None:
    from unittest.mock import MagicMock

    from app.core import task_dispatch

    published: list[dict] = []
    connection = MagicMock()
    connection.__enter__.return_value = connection
    connection.Producer.return_value.publish.side_effect = lambda body, **kw: published.append(
        {"body": body, **kw}
    )
    seen: list[str] = []
    monkeypatch.setattr(
        task_dispatch, "Connection", lambda url, **kw: seen.append(url) or connection
    )
    monkeypatch.setenv("SIMPLE_BROKER_URL", "amqp://guest:guest@rabbit:5672//")

    await task_dispatch.TaskDispatcher().send("task-1", "ocr", "simple")

    assert seen == ["amqp://guest:guest@rabbit:5672//"]
    assert published[0]["body"] == {"task_id": "task-1"}
    assert published[0]["routing_key"] == "ocr"


@pytest.mark.parametrize("url", ["", "redis://x:6379/0"])
async def test_a_simple_task_without_a_usable_broker_is_refused(monkeypatch, url: str) -> None:
    from app.core import task_dispatch

    monkeypatch.setenv("SIMPLE_BROKER_URL", url)

    with pytest.raises(RuntimeError):
        await task_dispatch.TaskDispatcher().send("task-1", "ocr", "simple")


# --- what a worker measured: energy, CO2, CPU, RAM, GPU ----------------------------------------

MEASURE = {
    "energy_kwh": 0.0004,
    "emissions_kg": 0.00002,
    "duration_seconds": 3.5,
    "cpu_energy_kwh": 0.0003,
    "ram_energy_kwh": 0.00005,
    "gpu_energy_kwh": 0.00005,
    "cpu_power_watts": 28.5,
    "ram_power_watts": 4.0,
    "gpu_power_watts": 12.0,
    "cpu_utilisation_percent": 85.5,
    "ram_peak_bytes": 512_000_000,
    "estimated": True,
    "country_iso_code": "FRA",
    "codecarbon_version": "3.0.0",
}


async def _run(
    client: httpx.AsyncClient, service: dict, how: str = "complete", **body: object
) -> dict:
    """A task that a worker takes and finishes with `body` (the output, or the error, and the
    measure); what the person who asked reads back."""
    task = await _task(client, service)
    base, headers = f"/api/registry/tasks/{task['id']}", service["headers"]
    await client.post(f"{base}/start", headers=headers)
    payload = {"output": {"pages": []}, **body} if how == "complete" else {"error": "boom", **body}
    await client.post(f"{base}/{how}", json=payload, headers=headers)
    sign_in_as(ADMIN, is_admin=True)
    return (await client.get(f"/api/tasks/{task['id']}")).json()


async def test_a_worker_sends_what_it_measured_when_it_completes_a_task(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)

    task = await _run(client, service, emissions=MEASURE)

    assert task["status"] == "succeeded"
    assert (task["energy_kwh"], task["emissions_kg"]) == (0.0004, 0.00002)
    assert task["emissions_estimated"] is True
    assert task["emissions"] == MEASURE
    # The list shows the totals, not the whole measure.
    listed = (await client.get("/api/tasks", params={"service_id": service["id"]})).json()
    [summary] = listed["items"]
    assert summary["energy_kwh"] == 0.0004 and "emissions" not in summary


async def test_a_task_that_fails_has_consumed_energy_too(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)

    task = await _run(client, service, "fail", emissions=MEASURE)

    assert (task["status"], task["error"]) == ("failed", "boom")
    assert task["energy_kwh"] == 0.0004 and task["emissions"]["cpu_energy_kwh"] == 0.0003


async def test_a_task_off_contract_keeps_its_measure(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)

    task = await _run(client, service, output={"nope": 1}, emissions=MEASURE)

    assert task["status"] == "failed" and "output" in task["error"]
    assert task["energy_kwh"] == 0.0004


async def test_a_task_with_no_measure_has_none_and_nothing_changes(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)

    task = await _run(client, service)

    assert task["status"] == "succeeded"
    assert task["energy_kwh"] is None and task["emissions_kg"] is None
    assert task["emissions_estimated"] is None and task["emissions"] is None


async def test_only_the_energy_and_the_co2_are_required_and_unknown_fields_are_ignored(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)

    task = await _run(
        client, service, emissions={"energy_kwh": 1, "emissions_kg": 2, "future_field": "x"}
    )

    assert task["emissions"] == {
        "energy_kwh": 1,
        "emissions_kg": 2,
        **{key: None for key in MEASURE if key not in ("energy_kwh", "emissions_kg")},
    }


@pytest.mark.parametrize(
    "measure",
    [
        {"energy_kwh": -1, "emissions_kg": 0},  # negative
        {"emissions_kg": 1},  # no energy
        {"energy_kwh": "a lot", "emissions_kg": 1},  # not a number
        {"energy_kwh": 1, "emissions_kg": 1, "ram_peak_bytes": -5},
        {"energy_kwh": 1, "emissions_kg": 1, "estimated": "maybe"},
        {"energy_kwh": 1, "emissions_kg": 1, "country_iso_code": "x" * 50},
        "not an object",
        [1, 2],
        42,
    ],
)
async def test_a_measure_that_is_off_never_keeps_the_task_from_completing(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher, measure: object
) -> None:
    service = await _service(client)

    done = await _run(client, service, emissions=measure)
    failed = await _run(client, service, "fail", emissions=measure)

    for task, status in ((done, "succeeded"), (failed, "failed")):
        assert task["status"] == status  # the output / the error went through
        assert task["energy_kwh"] is None and task["emissions"] is None


async def test_an_infinite_measure_is_ignored_too(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    task = await _task(client, service)
    base, headers = f"/api/registry/tasks/{task['id']}", service["headers"]
    await client.post(f"{base}/start", headers=headers)
    # JSON that Python writes for an infinite float, which a worker could send.
    body = '{"output": {"pages": []}, "emissions": {"energy_kwh": Infinity, "emissions_kg": 1}}'

    done = await client.post(
        f"{base}/complete", content=body, headers={**headers, "Content-Type": "application/json"}
    )

    assert done.status_code == 204
    sign_in_as(ADMIN, is_admin=True)
    read = (await client.get(f"/api/tasks/{task['id']}")).json()
    assert read["status"] == "succeeded" and read["energy_kwh"] is None


async def test_the_worker_that_took_a_task_is_kept_on_it(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    other = await _service(client)
    registered = await client.post(
        "/api/registry/register",
        json={"service": service["name"], "queue": service["queue"]},
        headers=service["headers"],
    )
    instance = registered.json()["instance_id"]
    foreign = (
        await client.post(
            "/api/registry/register",
            json={"service": other["name"], "queue": other["queue"]},
            headers=other["headers"],
        )
    ).json()["instance_id"]

    async def taken_by(instance_id: str | None) -> dict:
        task = await _task(client, service)
        url = f"/api/registry/tasks/{task['id']}/start"
        body = {"instance_id": instance_id} if instance_id else None
        assert (await client.post(url, json=body, headers=service["headers"])).status_code == 200
        sign_in_as(ADMIN, is_admin=True)
        return (await client.get(f"/api/tasks/{task['id']}")).json()

    assert (await taken_by(instance))["worker_instance"] == instance
    # No body, an instance nobody registered, or one of another service: nothing is kept.
    assert (await taken_by(None))["worker_instance"] is None
    assert (await taken_by("made-up"))["worker_instance"] is None
    assert (await taken_by(foreign))["worker_instance"] is None


async def test_the_dashboard_adds_up_what_was_measured_and_skips_what_was_not(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    sign_in_as(ADMIN, is_admin=True)
    small = {"energy_kwh": 0.001, "emissions_kg": 0.0001, "cpu_energy_kwh": 0.0008}
    big = {
        "energy_kwh": 0.003,
        "emissions_kg": 0.0003,
        "ram_peak_bytes": 2_000,
        "cpu_utilisation_percent": 50,
        "estimated": True,
    }
    await _run(client, service, emissions=small)
    await _run(client, service, "fail", emissions=big)  # a failed task consumed too
    await _run(client, service)  # not measured: left out, not counted as zero
    pending = await _task(client, service)  # not even started
    assert pending["status"] == "pending"
    sign_in_as(ADMIN, is_admin=True)
    mine = {"scope": "all", "days": 1}
    stats = (await client.get("/api/tasks/stats", params=mine)).json()

    [kind] = [k for k in stats["tasks"] if k["service_id"] == service["id"] and k["task_name"]]
    emissions = kind["emissions"]
    assert kind["total"] == 4 and emissions["measured"] == 2 and emissions["estimated"] == 1
    assert emissions["energy_kwh"] == pytest.approx(0.004)
    assert emissions["emissions_kg"] == pytest.approx(0.0004)
    assert emissions["cpu_energy_kwh"] == pytest.approx(0.0008)
    # Per measured task: 2 of 4 tasks, so 0.002 and not 0.001.
    assert emissions["average_energy_kwh"] == pytest.approx(0.002)
    assert emissions["average_emissions_kg"] == pytest.approx(0.0002)
    assert emissions["average_cpu_utilisation_percent"] == 50
    assert emissions["max_ram_peak_bytes"] == 2_000 and emissions["p95_ram_peak_bytes"] == 2_000
    [row] = [s for s in stats["services"] if s["service_id"] == service["id"]]
    assert row["emissions"]["measured"] == 2
    assert row["emissions"]["energy_kwh"] == pytest.approx(0.004)
    # The platform total adds up every service the tests created: at least these two tasks.
    assert stats["emissions"]["measured"] >= 2
    assert stats["emissions"]["energy_kwh"] >= 0.004
    today = stats["timeline"][-1]
    assert today["energy_kwh"] >= 0.004 and today["emissions_kg"] >= 0.0004


async def test_a_service_nobody_measured_has_empty_emissions_not_zero_averages(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    person = _email("admin")
    await _tasks_in_states(client, service, person, "succeeded", "failed")

    stats = (await client.get("/api/tasks/stats")).json()

    [kind] = stats["tasks"]
    assert kind["emissions"]["measured"] == 0
    assert kind["emissions"]["energy_kwh"] == 0
    assert kind["emissions"]["average_energy_kwh"] is None
    assert kind["emissions"]["average_emissions_kg"] is None
    assert kind["emissions"]["max_ram_peak_bytes"] is None
    assert stats["emissions"]["measured"] == 0
    assert stats["timeline"][-1]["energy_kwh"] == 0


async def test_people_only_add_up_their_own_measured_tasks(
    client: httpx.AsyncClient, dispatcher: FakeDispatcher
) -> None:
    service = await _service(client)
    mine, someone = _email("mine"), _email("someone")
    for person in (mine, someone):
        sign_in_as(person, is_admin=True)
        task = (await _create(client, service)).json()
        base, headers = f"/api/registry/tasks/{task['id']}", service["headers"]
        await client.post(f"{base}/start", headers=headers)
        body = {"output": {"pages": []}, "emissions": {"energy_kwh": 1, "emissions_kg": 1}}
        await client.post(f"{base}/complete", json=body, headers=headers)

    sign_in_as(mine, is_admin=True)
    stats = (await client.get("/api/tasks/stats")).json()

    assert stats["emissions"]["measured"] == 1 and stats["emissions"]["energy_kwh"] == 1
