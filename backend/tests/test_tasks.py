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
        self.broken = False

    async def send(self, task_id: str, queue: str) -> None:
        if self.broken:
            raise ConnectionError("broker down")
        self.sent.append((task_id, queue))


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
    page = (await client.get("/api/admin/services", params={"limit": 100})).json()
    service = next(s for s in page["items"] if s["name"] == name)
    return {**service, "headers": headers}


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
