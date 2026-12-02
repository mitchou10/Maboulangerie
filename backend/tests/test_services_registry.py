import uuid
from datetime import datetime, timedelta

import httpx
import pytest
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.registry import ALIVE_TTL_SECONDS, FORGET_AFTER, now, service_status
from app.models.service import ServiceInstance, WorkerKey
from tests.helpers import sign_in_as

pytestmark = pytest.mark.anyio

ADMIN = "platform-admin@example.com"


def _name() -> str:
    return f"svc-{uuid.uuid4()}"


async def _key(client: httpx.AsyncClient, **options: object) -> dict:
    sign_in_as(ADMIN, is_admin=True)
    response = await client.post("/api/admin/worker-keys", json={"label": "ci", **options})
    assert response.status_code == 201
    return response.json()


def _auth(key: dict) -> dict[str, str]:
    return {"X-API-Key": key["key"]}


async def _register(
    client: httpx.AsyncClient, key: dict, service: str, **extra: object
) -> httpx.Response:
    # Each service gets its own queue unless the test names one: a queue has a single owner.
    body = {"service": service, "queue": f"q-{service}", **extra}
    return await client.post("/api/registry/register", json=body, headers=_auth(key))


async def _find(client: httpx.AsyncClient, name: str) -> dict:
    sign_in_as(ADMIN, is_admin=True)
    page = (await client.get("/api/admin/services", params={"limit": 100})).json()
    return next(s for s in page["items"] if s["name"] == name)


async def _age(session: AsyncSession, instance_id: str, age: timedelta) -> None:
    await session.execute(
        update(ServiceInstance)
        .where(ServiceInstance.instance_id == instance_id)
        .values(last_heartbeat_at=now() - age)
    )
    await session.commit()


# --- status rules -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("alive", "silent", "registered", "expected"),
    [
        (2, 0, True, "healthy"),
        (1, 0, True, "healthy"),
        (1, 1, True, "degraded"),
        (0, 2, True, "down"),
        (0, 0, True, "down"),
        (0, 0, False, "pending"),
    ],
)
def test_service_status(alive: int, silent: int, registered: bool, expected: str) -> None:
    assert service_status(alive=alive, silent=silent, registered=registered) == expected


# --- registering ------------------------------------------------------------------------------


async def test_registering_creates_the_service_and_gives_an_instance_id(
    client: httpx.AsyncClient,
) -> None:
    key, name = await _key(client), _name()

    response = await _register(client, key, name, description="Texte", version="1.2.3")

    assert response.status_code == 200
    body = response.json()
    assert body["service"] == name
    uuid.UUID(body["instance_id"])  # the backend chose it
    service = await _find(client, name)
    assert service["description"] == "Texte"
    assert service["status"] == "healthy"
    assert (service["alive_instances"], service["silent_instances"]) == (1, 0)
    assert service["registered_at"] is not None


async def test_each_registration_is_a_new_instance_with_its_own_id(
    client: httpx.AsyncClient,
) -> None:
    key, name = await _key(client), _name()

    first = (await _register(client, key, name)).json()
    second = (await _register(client, key, name)).json()

    assert first["instance_id"] != second["instance_id"]
    assert (await _find(client, name))["alive_instances"] == 2


async def test_the_service_name_is_matched_ignoring_case(client: httpx.AsyncClient) -> None:
    key, name = await _key(client), _name()

    await _register(client, key, name)
    await _register(client, key, name.upper())

    assert (await _find(client, name))["alive_instances"] == 2


async def test_re_registering_with_the_given_id_refreshes_that_instance(
    client: httpx.AsyncClient,
) -> None:
    key, name = await _key(client), _name()
    first = (await _register(client, key, name, version="1")).json()

    again = await _register(client, key, name, instance_id=first["instance_id"], version="2")

    assert again.json()["instance_id"] == first["instance_id"]
    assert (await _find(client, name))["alive_instances"] == 1
    sign_in_as(ADMIN, is_admin=True)
    service = await _find(client, name)
    items = (await client.get(f"/api/admin/services/{service['id']}/instances")).json()["items"]
    assert [i["version"] for i in items] == ["2"]


async def test_an_instance_id_cannot_be_taken_over_by_another_service(
    client: httpx.AsyncClient,
) -> None:
    key = await _key(client)
    mine = (await _register(client, key, _name())).json()

    stolen = await _register(client, key, _name(), instance_id=mine["instance_id"])

    assert stolen.status_code == 409


async def test_a_worker_does_not_rewrite_an_existing_description(
    client: httpx.AsyncClient,
) -> None:
    key, name = await _key(client), _name()
    await _register(client, key, name, description="Written by the first worker")

    await _register(client, key, name, description="Another worker's idea")

    assert (await _find(client, name))["description"] == "Written by the first worker"


async def test_a_description_fills_in_an_empty_one(client: httpx.AsyncClient) -> None:
    sign_in_as(ADMIN, is_admin=True)
    name = _name()
    await client.post("/api/admin/services", json={"name": name})
    key = await _key(client)

    await _register(client, key, name, description="From the worker")

    assert (await _find(client, name))["description"] == "From the worker"


# --- keys -------------------------------------------------------------------------------------


@pytest.mark.parametrize("headers", [{}, {"X-API-Key": "mbk_nope"}])
async def test_the_registry_rejects_missing_or_unknown_keys(
    client: httpx.AsyncClient, headers: dict[str, str]
) -> None:
    response = await client.post("/api/registry/register", json={"service": "x"}, headers=headers)

    assert response.status_code == 401


async def test_the_full_key_is_only_returned_once(client: httpx.AsyncClient) -> None:
    created = await _key(client, service_name="OCR")

    sign_in_as(ADMIN, is_admin=True)
    listed = (await client.get("/api/admin/worker-keys")).json()["items"]

    assert created["key"].startswith("mbk_")
    assert created["key"].startswith(created["prefix"])
    mine = next(k for k in listed if k["id"] == created["id"])
    assert "key" not in mine
    assert mine["service_name"] == "OCR"


async def test_a_revoked_key_no_longer_works(client: httpx.AsyncClient) -> None:
    key = await _key(client)
    assert (await _register(client, key, _name())).status_code == 200

    sign_in_as(ADMIN, is_admin=True)
    assert (await client.delete(f"/api/admin/worker-keys/{key['id']}")).status_code == 204

    assert (await _register(client, key, _name())).status_code == 401


async def test_a_key_is_short_lived_by_default(client: httpx.AsyncClient) -> None:
    created = await _key(client)

    expires = datetime.fromisoformat(created["expires_at"])
    assert timedelta(minutes=59) < expires - now() <= timedelta(hours=1)


async def test_a_key_can_be_made_to_never_expire(client: httpx.AsyncClient) -> None:
    created = await _key(client, expires_in_seconds=None)

    assert created["expires_at"] is None


@pytest.mark.parametrize("seconds", [0, 59, 365 * 24 * 3600 + 1])
async def test_the_validity_must_be_reasonable(client: httpx.AsyncClient, seconds: int) -> None:
    sign_in_as(ADMIN, is_admin=True)

    response = await client.post("/api/admin/worker-keys", json={"expires_in_seconds": seconds})

    assert response.status_code == 422


async def test_an_expired_key_cannot_register_but_its_instances_keep_their_heartbeat(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    key, name = await _key(client), _name()
    instance = (await _register(client, key, name)).json()["instance_id"]

    await session.execute(
        update(WorkerKey).where(WorkerKey.id == uuid.UUID(key["id"])).values(expires_at=now())
    )
    await session.commit()

    refused = await _register(client, key, name)
    beat = await client.post(
        "/api/registry/heartbeat", json={"instance_id": instance}, headers=_auth(key)
    )

    assert refused.status_code == 401
    assert "expired" in refused.json()["detail"]
    assert beat.status_code == 204
    assert (await _find(client, name))["status"] == "healthy"


async def test_a_key_limited_to_a_service_only_registers_that_service(
    client: httpx.AsyncClient,
) -> None:
    name = _name()
    key = await _key(client, service_name=name.upper())

    allowed = await _register(client, key, name)
    refused = await _register(client, key, _name())

    assert allowed.status_code == 200
    assert refused.status_code == 403


async def test_a_limited_key_cannot_touch_another_services_instances(
    client: httpx.AsyncClient,
) -> None:
    name = _name()
    free_key, limited_key = await _key(client), await _key(client, service_name=_name())
    instance = (await _register(client, free_key, name)).json()["instance_id"]

    beat = await client.post(
        "/api/registry/heartbeat", json={"instance_id": instance}, headers=_auth(limited_key)
    )
    await client.delete(f"/api/registry/instances/{instance}", headers=_auth(limited_key))

    assert beat.status_code == 404
    assert (await _find(client, name))["alive_instances"] == 1


async def test_only_a_platform_admin_manages_services_and_keys(client: httpx.AsyncClient) -> None:
    sign_in_as("baker@example.com", is_admin=False)

    assert (await client.get("/api/admin/services")).status_code == 403
    assert (await client.post("/api/admin/services", json={"name": "x"})).status_code == 403
    assert (await client.get("/api/admin/worker-keys")).status_code == 403
    assert (await client.post("/api/admin/worker-keys", json={})).status_code == 403


# --- heartbeat, health ------------------------------------------------------------------------


async def test_heartbeat_keeps_an_instance_alive_and_unknown_ones_get_404(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    key, name = await _key(client), _name()
    instance = (await _register(client, key, name)).json()["instance_id"]

    # The instance goes quiet...
    await _age(session, instance, timedelta(seconds=ALIVE_TTL_SECONDS + 5))
    silent = await _find(client, name)
    assert (silent["status"], silent["alive_instances"], silent["silent_instances"]) == (
        "down",
        0,
        1,
    )

    # ...then a heartbeat brings it back.
    beat = await client.post(
        "/api/registry/heartbeat", json={"instance_id": instance}, headers=_auth(key)
    )
    assert beat.status_code == 204
    assert (await _find(client, name))["status"] == "healthy"

    unknown = await client.post(
        "/api/registry/heartbeat", json={"instance_id": "zzz"}, headers=_auth(key)
    )
    assert unknown.status_code == 404


async def test_a_silent_instance_makes_the_service_degraded_until_it_is_forgotten(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    key, name = await _key(client), _name()
    await _register(client, key, name)
    crashed = (await _register(client, key, name)).json()["instance_id"]

    await _age(session, crashed, timedelta(seconds=ALIVE_TTL_SECONDS + 5))
    degraded = await _find(client, name)
    assert (degraded["status"], degraded["alive_instances"], degraded["silent_instances"]) == (
        "degraded",
        1,
        1,
    )

    # Past the forgetting delay the service stops expecting it.
    await _age(session, crashed, FORGET_AFTER + timedelta(seconds=5))
    healthy = await _find(client, name)
    assert (healthy["status"], healthy["silent_instances"]) == ("healthy", 0)


async def test_deregistering_removes_the_instance_at_once(client: httpx.AsyncClient) -> None:
    key, name = await _key(client), _name()
    instance = (await _register(client, key, name)).json()["instance_id"]

    response = await client.delete(f"/api/registry/instances/{instance}", headers=_auth(key))

    assert response.status_code == 204
    service = await _find(client, name)
    # Nothing runs any more, but it did register once: that's "down", not "pending".
    assert (service["alive_instances"], service["status"]) == (0, "down")


async def test_forgotten_instances_are_swept_on_the_next_registration(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    key, name = await _key(client), _name()
    old = (await _register(client, key, name)).json()["instance_id"]
    await _age(session, old, FORGET_AFTER + timedelta(minutes=1))

    new = (await _register(client, key, name)).json()["instance_id"]

    sign_in_as(ADMIN, is_admin=True)
    service = await _find(client, name)
    ids = [
        i["instance_id"]
        for i in (await client.get(f"/api/admin/services/{service['id']}/instances")).json()[
            "items"
        ]
    ]
    assert ids == [new]


# --- admin ------------------------------------------------------------------------------------


async def test_a_service_created_by_hand_is_pending_until_a_worker_registers(
    client: httpx.AsyncClient,
) -> None:
    sign_in_as(ADMIN, is_admin=True)
    name = _name()

    created = await client.post("/api/admin/services", json={"name": name, "description": "d"})

    assert created.status_code == 201
    assert created.json()["status"] == "pending"
    assert created.json()["registered_at"] is None
    await _register(client, await _key(client), name)
    assert (await _find(client, name))["status"] == "healthy"


async def test_service_names_are_unique_ignoring_case(client: httpx.AsyncClient) -> None:
    sign_in_as(ADMIN, is_admin=True)
    name = _name()
    await client.post("/api/admin/services", json={"name": name})

    response = await client.post("/api/admin/services", json={"name": name.upper()})

    assert response.status_code == 409


async def test_services_list_is_paginated(client: httpx.AsyncClient) -> None:
    key = await _key(client)
    await _register(client, key, _name())
    await _register(client, key, _name())
    sign_in_as(ADMIN, is_admin=True)

    page = (await client.get("/api/admin/services", params={"limit": 1})).json()

    assert len(page["items"]) == 1
    assert page["total"] >= 2


async def test_deleting_a_service_removes_it(client: httpx.AsyncClient) -> None:
    key, name = await _key(client), _name()
    await _register(client, key, name)
    service = await _find(client, name)

    assert (await client.delete(f"/api/admin/services/{service['id']}")).status_code == 204
    assert (await client.get(f"/api/admin/services/{service['id']}")).status_code == 404


# --- public catalogue -------------------------------------------------------------------------


async def test_the_public_catalogue_lists_registered_services(client: httpx.AsyncClient) -> None:
    key, name = await _key(client), _name()
    await _register(client, key, name, description="d")
    from app.core.security.factory import get_current_user
    from app.main import app

    app.dependency_overrides.pop(get_current_user, None)  # no sign-in: it is the landing page

    response = await client.get("/api/services")

    assert response.status_code == 200
    assert {"name": name, "description": "d"} in response.json()


# --- queues -----------------------------------------------------------------------------------


async def test_the_first_registration_declares_the_queue_of_the_service(
    client: httpx.AsyncClient,
) -> None:
    key = await _key(client)
    name = _name()
    assert (await _register(client, key, name, queue="ocr-queue")).status_code == 200
    assert (await _find(client, name))["queue"] == "ocr-queue"


async def test_registering_requires_a_queue(client: httpx.AsyncClient) -> None:
    key = await _key(client)
    response = await client.post(
        "/api/registry/register", json={"service": _name()}, headers=_auth(key)
    )
    assert response.status_code == 422


async def test_workers_of_the_same_service_share_its_queue(client: httpx.AsyncClient) -> None:
    key = await _key(client)
    name, queue = _name(), f"q-{uuid.uuid4()}"
    first = await _register(client, key, name, queue=queue)
    second = await _register(client, key, name, queue=queue.upper())
    assert (first.status_code, second.status_code) == (200, 200)


async def test_a_queue_cannot_belong_to_two_services(client: httpx.AsyncClient) -> None:
    key = await _key(client)
    queue = f"q-{uuid.uuid4()}"
    owner, intruder = _name(), _name()
    await _register(client, key, owner, queue=queue)

    response = await _register(client, key, intruder, queue=queue)
    assert response.status_code == 409
    assert owner in response.json()["detail"]
    # The refused service was not created.
    sign_in_as(ADMIN, is_admin=True)
    page = (await client.get("/api/admin/services", params={"limit": 100})).json()
    names = [s["name"] for s in page["items"]]
    assert owner in names
    assert intruder not in names


async def test_a_service_keeps_the_queue_it_declared(client: httpx.AsyncClient) -> None:
    key = await _key(client)
    name = _name()
    await _register(client, key, name, queue="first")
    response = await _register(client, key, name, queue=f"other-{uuid.uuid4()}")
    assert response.status_code == 409
    assert (await _find(client, name))["queue"] == "first"


async def test_a_service_created_without_a_queue_takes_the_first_one_declared(
    client: httpx.AsyncClient,
) -> None:
    key = await _key(client)
    name = _name()
    sign_in_as(ADMIN, is_admin=True)
    await client.post("/api/admin/services", json={"name": name})
    assert (await _find(client, name))["queue"] is None

    await _register(client, key, name, queue="declared")
    assert (await _find(client, name))["queue"] == "declared"


async def test_an_admin_can_create_a_service_with_a_queue_but_not_a_taken_one(
    client: httpx.AsyncClient,
) -> None:
    sign_in_as(ADMIN, is_admin=True)
    queue = f"q-{uuid.uuid4()}"
    created = await client.post("/api/admin/services", json={"name": _name(), "queue": queue})
    assert created.status_code == 201
    assert created.json()["queue"] == queue
    taken = await client.post("/api/admin/services", json={"name": _name(), "queue": queue})
    assert taken.status_code == 409


# --- the tasks a worker declares -----------------------------------------------------------------

INPUT = {"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]}
OUTPUT = {"type": "object", "properties": {"text": {"type": "string"}}}


def _task(name: str = "read", **schemas: object) -> dict:
    return {"name": name, "description": "Reads a document", **schemas}


def _tasks(service: dict) -> dict[str, dict]:
    return {task["name"]: task for task in service["tasks"]}


async def test_a_worker_declares_its_tasks_with_their_contracts(client: httpx.AsyncClient) -> None:
    key = await _key(client)
    name = _name()
    tasks = [
        _task("read", input_schema=INPUT, output_schema=OUTPUT),
        _task("classify", description="Sorts documents"),
    ]
    assert (await _register(client, key, name, tasks=tasks)).status_code == 200

    declared = _tasks(await _find(client, name))
    assert sorted(declared) == ["classify", "read"]
    assert declared["read"]["input_schema"] == INPUT
    assert declared["read"]["output_schema"] == OUTPUT
    assert declared["read"]["params_schema"] is None
    assert declared["classify"]["description"] == "Sorts documents"


async def test_declaring_tasks_is_optional(client: httpx.AsyncClient) -> None:
    key = await _key(client)
    name = _name()
    await _register(client, key, name)
    assert (await _find(client, name))["tasks"] == []


async def test_invalid_task_declarations_are_refused(client: httpx.AsyncClient) -> None:
    key = await _key(client)
    bad = [
        [_task(input_schema={"type": "not-a-type"})],
        [_task("has space")],
        [_task("read"), _task("READ")],  # the same name twice
    ]
    for tasks in bad:
        response = await _register(client, key, _name(), tasks=tasks)
        assert response.status_code == 422, tasks


async def test_workers_of_a_service_can_declare_the_same_tasks(client: httpx.AsyncClient) -> None:
    key = await _key(client)
    name, queue = _name(), f"q-{uuid.uuid4()}"
    tasks = [_task(input_schema=INPUT)]
    first = await _register(client, key, name, queue=queue, tasks=tasks)
    second = await _register(client, key, name, queue=queue, tasks=tasks)
    assert (first.status_code, second.status_code) == (200, 200)
    assert len((await _find(client, name))["tasks"]) == 1


async def test_a_worker_cannot_replace_the_contract_of_a_task(client: httpx.AsyncClient) -> None:
    key = await _key(client)
    name, queue = _name(), f"q-{uuid.uuid4()}"
    await _register(client, key, name, queue=queue, tasks=[_task(input_schema=INPUT)])

    other = await _register(
        client, key, name, queue=queue, tasks=[_task(input_schema={"type": "string"})]
    )
    assert other.status_code == 409
    assert "read" in other.json()["detail"]
    assert _tasks(await _find(client, name))["read"]["input_schema"] == INPUT


async def test_a_worker_can_complete_a_task_and_add_new_ones(client: httpx.AsyncClient) -> None:
    key = await _key(client)
    name, queue = _name(), f"q-{uuid.uuid4()}"
    await _register(client, key, name, queue=queue, tasks=[_task(input_schema=INPUT)])
    await _register(
        client,
        key,
        name,
        queue=queue,
        tasks=[_task(output_schema=OUTPUT), _task("other")],
    )
    declared = _tasks(await _find(client, name))
    assert sorted(declared) == ["other", "read"]
    assert (declared["read"]["input_schema"], declared["read"]["output_schema"]) == (INPUT, OUTPUT)


async def test_an_admin_changes_removes_and_deletes_a_task_definition(
    client: httpx.AsyncClient,
) -> None:
    key = await _key(client)
    name, queue = _name(), f"q-{uuid.uuid4()}"
    await _register(client, key, name, queue=queue, tasks=[_task(input_schema=INPUT)])
    service = await _find(client, name)
    url = f"/api/admin/services/{service['id']}/tasks/READ"  # the name is matched ignoring case

    sign_in_as(ADMIN, is_admin=True)
    kept = await client.patch(url, json={"description": "New"})
    assert (kept.json()["description"], kept.json()["input_schema"]) == ("New", INPUT)
    removed = await client.patch(url, json={"input_schema": None})
    assert removed.json()["input_schema"] is None
    assert (await client.patch(url, json={"output_schema": {"type": 3}})).status_code == 422

    # With the schema removed, a worker can declare a new contract.
    new = {"type": "string"}
    again = await _register(client, key, name, queue=queue, tasks=[_task(input_schema=new)])
    assert again.status_code == 200
    sign_in_as(ADMIN, is_admin=True)
    assert _tasks(await _find(client, name))["read"]["input_schema"] == new

    assert (await client.delete(url)).status_code == 204
    assert (await client.delete(url)).status_code == 404
    assert (
        await client.patch(f"/api/admin/services/{uuid.uuid4()}/tasks/x", json={})
    ).status_code == 404
    assert (await _find(client, name))["tasks"] == []


async def test_an_api_key_used_as_a_worker_key_is_told_apart(client: httpx.AsyncClient) -> None:
    sign_in_as(f"person-{uuid.uuid4()}@example.com", is_admin=False)
    api_key = (await client.post("/api/me/api-keys", json={})).json()["key"]
    response = await client.post(
        "/api/registry/register",
        json={"service": _name(), "queue": "q"},
        headers={"X-API-Key": api_key},
    )
    assert response.status_code == 401
    assert "not a worker key" in response.json()["detail"]


# --- service types ----------------------------------------------------------------------------


async def test_a_service_is_a_celery_service_unless_its_worker_says_otherwise(
    client: httpx.AsyncClient,
) -> None:
    key = await _key(client)
    celery_name, simple_name = _name(), _name()
    assert (await _register(client, key, celery_name)).status_code == 200
    assert (await _register(client, key, simple_name, type="simple")).status_code == 200

    assert (await _find(client, celery_name))["type"] == "celery"
    assert (await _find(client, simple_name))["type"] == "simple"


async def test_a_service_keeps_the_type_it_first_registered_with(
    client: httpx.AsyncClient,
) -> None:
    key = await _key(client)
    name, queue = _name(), f"q-{uuid.uuid4()}"
    await _register(client, key, name, queue=queue, type="simple")

    response = await _register(client, key, name, queue=queue, type="celery")

    assert response.status_code == 409
    assert "simple" in response.json()["detail"]
    assert (await _find(client, name))["type"] == "simple"


async def test_an_unknown_service_type_is_refused(client: httpx.AsyncClient) -> None:
    key = await _key(client)
    assert (await _register(client, key, _name(), type="carrier-pigeon")).status_code == 422
