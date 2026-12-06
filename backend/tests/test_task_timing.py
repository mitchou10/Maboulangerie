"""Waiting and running times, the line of a service, the place of a task, the time left."""

import uuid
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.registry import now
from app.models.service import ServiceInstance
from app.models.task import Task
from tests.helpers import sign_in_as
from tests.test_tasks import (
    ADMIN,
    FakeDispatcher,
    _create,
    _email,
    _member_of_a_group_with,
    _service,
    dispatcher,  # noqa: F401  (fixture)
)

pytestmark = pytest.mark.anyio


async def _task(
    session: AsyncSession,
    service: dict,
    name: str = "read",
    *,
    status: str = "pending",
    created: float = 60,
    waited: float | None = None,
    ran: float | None = None,
    progress: int = 0,
) -> Task:
    """A task made `created` seconds ago; it started after `waited` seconds and (for a finished one)
    ran for `ran` seconds. Dates are set by hand: the tests do not sleep."""
    at = now() - timedelta(seconds=created)
    started = at + timedelta(seconds=waited) if waited is not None else None
    task = Task(
        service_id=uuid.UUID(service["id"]),
        task_name=name,
        owner_email_index="someone",
        status=status,
        progress=progress,
        created_at=at,
        started_at=started,
        finished_at=started + timedelta(seconds=ran) if started and ran is not None else None,
    )
    session.add(task)
    await session.commit()
    return task


async def _history(session: AsyncSession, service: dict, name: str, seconds: float, n: int = 6):
    """`n` tasks of the type that succeeded, each after `seconds` of work."""
    for index in range(n):
        await _task(
            session, service, name, status="succeeded", created=1000 - index, waited=1, ran=seconds
        )


async def _admin_get(client: httpx.AsyncClient, task: Task) -> dict:
    sign_in_as(ADMIN, is_admin=True)
    response = await client.get(f"/api/tasks/{task.id}")
    assert response.status_code == 200
    return response.json()


async def _silence_workers(session: AsyncSession, service: dict) -> None:
    await session.execute(
        update(ServiceInstance)
        .where(ServiceInstance.service_id == uuid.UUID(service["id"]))
        .values(last_heartbeat_at=now() - timedelta(hours=1))
    )
    await session.commit()


async def _register_worker(client: httpx.AsyncClient, service: dict, concurrency: int) -> None:
    response = await client.post(
        "/api/registry/register",
        json={
            "service": service["name"],
            "queue": service["queue"],
            "info": {"concurrency": concurrency},
        },
        headers=service["headers"],
    )
    assert response.status_code == 200


# --- wait and run ------------------------------------------------------------------------------


async def test_a_task_tells_how_long_it_waited_and_how_long_it_ran(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    service = await _service(client)
    done = await _task(session, service, status="succeeded", waited=5, ran=2)
    running = await _task(session, service, status="running", waited=3)
    waiting = await _task(session, service)

    assert {k: (await _admin_get(client, done))[k] for k in ("wait_seconds", "run_seconds")} == {
        "wait_seconds": 5,
        "run_seconds": 2,
    }
    assert {k: (await _admin_get(client, running))[k] for k in ("wait_seconds", "run_seconds")} == {
        "wait_seconds": 3,
        "run_seconds": None,
    }
    assert {k: (await _admin_get(client, waiting))[k] for k in ("wait_seconds", "run_seconds")} == {
        "wait_seconds": None,
        "run_seconds": None,
    }


async def test_a_task_that_failed_without_starting_has_neither(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    service = await _service(client)
    never = await _task(session, service, status="failed")

    body = await _admin_get(client, never)

    assert (body["wait_seconds"], body["run_seconds"]) == (None, None)
    assert body["queue"] is None


async def test_the_lists_carry_the_times_too(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    service = await _service(client)
    await _task(session, service, status="succeeded", waited=4, ran=1)

    sign_in_as(ADMIN, is_admin=True)
    items = (
        await client.get("/api/tasks", params={"scope": "all", "service_id": service["id"]})
    ).json()["items"]

    assert (items[0]["wait_seconds"], items[0]["run_seconds"]) == (4, 1)


async def test_the_stats_separate_the_wait_from_the_run(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    service = await _service(client)
    await _task(session, service, status="succeeded", waited=2, ran=10)
    await _task(session, service, status="succeeded", waited=6, ran=20)
    # Started and failed: it waited too. Not started: it waited for nothing yet, it counts for none.
    await _task(session, service, status="failed", waited=10, ran=1)
    await _task(session, service)

    sign_in_as(ADMIN, is_admin=True)
    stats = (await client.get("/api/tasks/stats", params={"scope": "all"})).json()

    kind = next(
        t for t in stats["tasks"] if t["service_id"] == service["id"] and t["task_name"] == "read"
    )
    assert kind["average_wait_seconds"] == pytest.approx(6)
    assert kind["max_wait_seconds"] == pytest.approx(10)
    assert kind["p95_wait_seconds"] == pytest.approx(9.6)
    # The run time stays that of the tasks that succeeded.
    assert kind["average_duration_seconds"] == pytest.approx(15)
    row = next(s for s in stats["services"] if s["service_id"] == service["id"])
    assert row["average_wait_seconds"] == pytest.approx(6)


async def test_a_type_nobody_started_has_no_wait(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    service = await _service(client)
    await _task(session, service)

    sign_in_as(ADMIN, is_admin=True)
    stats = (await client.get("/api/tasks/stats", params={"scope": "all"})).json()

    kind = next(t for t in stats["tasks"] if t["service_id"] == service["id"])
    assert (kind["average_wait_seconds"], kind["max_wait_seconds"]) == (None, None)


# --- the line of a service ---------------------------------------------------------------------


async def test_a_queue_tells_what_waits_what_runs_and_who_is_there(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    service = await _service(client)
    await _register_worker(client, service, concurrency=3)
    await _task(session, service, created=300)
    await _task(session, service, created=30)
    await _task(session, service, status="running", created=20, waited=1)
    await _task(session, service, status="succeeded", created=20, waited=1, ran=1)

    sign_in_as(ADMIN, is_admin=True)
    queues = (await client.get("/api/queues", params={"service_id": service["id"]})).json()

    queue = next(q for q in queues if q["service_id"] == service["id"])
    assert (queue["pending"], queue["running"]) == (2, 1)
    assert queue["oldest_pending_age_seconds"] == pytest.approx(300, abs=5)
    # The worker that registered with the service, and the one that says it runs 3 at a time.
    assert queue["workers"] == 2
    assert queue["concurrency"] == 3 + 1
    assert queue["stalled"] is False


async def test_the_counts_of_a_queue_are_the_services_not_only_the_callers(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    service = await _service(client)
    baker = await _member_of_a_group_with(client, service)
    await _task(session, service)  # somebody else's

    sign_in_as(baker, is_admin=False)
    queue = next(
        q
        for q in (await client.get("/api/queues", params={"service_id": service["id"]})).json()
        if q["service_id"] == service["id"]
    )

    assert queue["pending"] == 1


async def test_a_queue_is_only_listed_to_who_may_use_the_service(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    service = await _service(client)
    await _task(session, service)

    sign_in_as(_email("outsider"), is_admin=False)
    queues = (await client.get("/api/queues", params={"service_id": service["id"]})).json()

    assert queues == []


async def test_tasks_that_wait_with_nobody_to_take_them_are_stalled(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    service = await _service(client)
    await _task(session, service, created=20 * 60)
    sign_in_as(ADMIN, is_admin=True)

    def stalled(service: dict) -> object:
        return client.get("/api/queues", params={"service_id": service["id"]})

    queue = next(q for q in (await stalled(service)).json() if q["service_id"] == service["id"])
    assert queue["stalled"] is False  # a worker is alive: it will take it

    await _silence_workers(session, service)
    queue = next(q for q in (await stalled(service)).json() if q["service_id"] == service["id"])
    assert (queue["workers"], queue["stalled"]) == (0, True)


async def test_a_short_wait_with_no_worker_is_not_stalled_yet(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    service = await _service(client)
    await _silence_workers(session, service)
    await _task(session, service, created=60)

    sign_in_as(ADMIN, is_admin=True)
    queue = next(
        q
        for q in (await client.get("/api/queues", params={"service_id": service["id"]})).json()
        if q["service_id"] == service["id"]
    )

    assert queue["stalled"] is False


async def test_a_task_that_runs_far_longer_than_its_type_is_reported_stalled(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    service = await _service(client)
    await _history(session, service, "read", 10)
    await _task(session, service, status="running", created=500, waited=1)

    sign_in_as(ADMIN, is_admin=True)
    queue = next(
        q
        for q in (await client.get("/api/queues", params={"service_id": service["id"]})).json()
        if q["service_id"] == service["id"]
    )

    assert (queue["stalled"], queue["stalled_running"]) == (True, 1)


# --- the place in the line ---------------------------------------------------------------------


async def test_a_pending_task_tells_its_place_and_the_length_of_the_line(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    service = await _service(client)
    other = await _service(client)
    first = await _task(session, service, created=300)
    second = await _task(session, service, created=200)
    third = await _task(session, service, created=100)
    await _task(session, other, created=400)  # another service's line does not count
    await _task(session, service, status="running", created=500, waited=1)  # started: not in line

    places = [(await _admin_get(client, t))["queue"] for t in (first, second, third)]

    assert [(p["queue_position"], p["queue_length"]) for p in places] == [(1, 3), (2, 3), (3, 3)]


async def test_a_task_that_started_has_no_place(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    service = await _service(client)
    running = await _task(session, service, status="running", waited=1)

    queue = (await _admin_get(client, running))["queue"]

    assert (queue["queue_position"], queue["queue_length"]) == (None, None)


# --- the time left -----------------------------------------------------------------------------


async def test_a_running_task_has_what_is_left_of_the_typical_duration(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    service = await _service(client)
    await _history(session, service, "read", 10)
    task = await _task(session, service, status="running", created=10, waited=0)
    # Started 4 s ago: 6 s left of the 10 that the type takes.
    await session.execute(
        update(Task).where(Task.id == task.id).values(started_at=now() - timedelta(seconds=4))
    )
    await session.commit()

    queue = (await _admin_get(client, task))["queue"]

    assert queue["eta_low_seconds"] == pytest.approx(6, abs=1)
    assert queue["eta_high_seconds"] == pytest.approx(6, abs=1)
    assert queue["longer_than_usual"] is False


async def test_the_progress_a_worker_reports_beats_the_typical_duration(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    service = await _service(client)
    await _history(session, service, "read", 100)
    # Halfway after 10 s: about 10 s left, whatever the history says.
    task = await _task(session, service, status="running", created=10, waited=0, progress=50)

    queue = (await _admin_get(client, task))["queue"]

    assert queue["eta_low_seconds"] == pytest.approx(10, abs=1.5)


async def test_a_task_longer_than_its_p95_is_flagged_instead_of_estimated(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    service = await _service(client)
    await _history(session, service, "read", 10)
    task = await _task(session, service, status="running", created=100, waited=0)

    queue = (await _admin_get(client, task))["queue"]

    assert queue["longer_than_usual"] is True
    assert (queue["eta_low_seconds"], queue["eta_high_seconds"]) == (None, None)


async def test_a_type_with_too_little_history_gets_no_estimate(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    service = await _service(client)
    await _history(session, service, "read", 10, n=4)  # five are needed
    running = await _task(session, service, status="running", created=10, waited=0)
    waiting = await _task(session, service)

    for task in (running, waiting):
        queue = (await _admin_get(client, task))["queue"]
        assert (queue["eta_low_seconds"], queue["eta_high_seconds"]) == (None, None)


async def test_a_pending_task_waits_for_each_task_ahead_by_the_duration_of_its_own_type(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    service = await _service(client)  # one worker, one task at a time
    await _history(session, service, "read", 10)
    await _history(session, service, "classify", 1)
    running = await _task(session, service, "read", status="running", created=30, waited=0)
    await session.execute(
        update(Task).where(Task.id == running.id).values(started_at=now() - timedelta(seconds=4))
    )
    await session.commit()
    await _task(session, service, "classify", created=20)  # a fast one in front: 1 s
    mine = await _task(session, service, "read", created=10)  # then mine: 10 s

    queue = (await _admin_get(client, mine))["queue"]

    # 6 s left of the running one + 1 s for the classify ahead + 10 s of its own.
    assert queue["queue_position"] == 2
    assert queue["eta_low_seconds"] == pytest.approx(17, abs=1.5)
    assert queue["eta_high_seconds"] >= queue["eta_low_seconds"]


async def test_more_slots_take_the_line_faster(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    service = await _service(client)
    await _history(session, service, "read", 10)
    for age in (50, 40, 30):
        await _task(session, service, "read", created=age)
    mine = await _task(session, service, "read", created=10)

    alone = (await _admin_get(client, mine))["queue"]["eta_low_seconds"]
    await _register_worker(client, service, concurrency=3)  # 1 + 3 slots
    shared = (await _admin_get(client, mine))["queue"]["eta_low_seconds"]

    assert alone == pytest.approx(3 * 10 + 10, abs=1)  # three ahead one by one, then its own
    assert shared == pytest.approx(3 * 10 / 4 + 10, abs=1)


async def test_nothing_is_promised_when_no_worker_is_alive(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    service = await _service(client)
    await _history(session, service, "read", 10)
    await _silence_workers(session, service)
    mine = await _task(session, service, "read")

    queue = (await _admin_get(client, mine))["queue"]

    assert (queue["eta_low_seconds"], queue["eta_high_seconds"]) == (None, None)
    assert queue["queue_position"] == 1


async def test_a_task_created_through_the_api_is_in_line(
    client: httpx.AsyncClient,
    dispatcher: FakeDispatcher,  # noqa: F811
) -> None:
    service = await _service(client)
    baker = await _member_of_a_group_with(client, service)
    sign_in_as(baker, is_admin=False)
    first = (await _create(client, service)).json()
    second = (await _create(client, service)).json()

    sign_in_as(baker, is_admin=False)
    places = [(await client.get(f"/api/tasks/{t['id']}")).json()["queue"] for t in (first, second)]

    assert [(p["queue_position"], p["queue_length"]) for p in places] == [(1, 2), (2, 2)]
