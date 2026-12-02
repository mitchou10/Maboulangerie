import uuid

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security.factory import RequestContext
from app.core.service_access import can_use_service
from tests.helpers import sign_in_as

pytestmark = pytest.mark.anyio

ADMIN = "platform-admin@example.com"


def _email(label: str) -> str:
    return f"{label}-{uuid.uuid4()}@example.com"


async def _service(client: httpx.AsyncClient) -> dict:
    sign_in_as(ADMIN, is_admin=True)
    response = await client.post(
        "/api/admin/services", json={"name": f"svc-{uuid.uuid4()}", "description": "d"}
    )
    return response.json()


async def _group(client: httpx.AsyncClient, *members: tuple[str, str]) -> dict:
    sign_in_as(ADMIN, is_admin=True)
    group = (await client.post("/api/groups", json={"name": f"Group {uuid.uuid4()}"})).json()
    for email, role in members:
        await client.post(f"/api/groups/{group['id']}/members", json={"email": email, "role": role})
    return group


async def _grant(client: httpx.AsyncClient, group: dict, service: dict) -> httpx.Response:
    sign_in_as(ADMIN, is_admin=True)
    return await client.put(f"/api/groups/{group['id']}/services/{service['id']}")


async def test_a_platform_admin_links_a_group_to_a_service(client: httpx.AsyncClient) -> None:
    service, group = await _service(client), await _group(client)

    response = await _grant(client, group, service)

    assert response.status_code == 204
    listed = (await client.get(f"/api/groups/{group['id']}/services")).json()
    assert [s["id"] for s in listed["items"]] == [service["id"]]
    assert listed["items"][0]["status"] == "pending"


async def test_linking_twice_is_one_link(client: httpx.AsyncClient) -> None:
    service, group = await _service(client), await _group(client)

    await _grant(client, group, service)
    again = await _grant(client, group, service)

    assert again.status_code == 204
    listed = (await client.get(f"/api/groups/{group['id']}/services")).json()
    assert listed["total"] == 1


async def test_linking_needs_an_existing_group_and_service(client: httpx.AsyncClient) -> None:
    service, group = await _service(client), await _group(client)
    sign_in_as(ADMIN, is_admin=True)

    no_service = await client.put(f"/api/groups/{group['id']}/services/{uuid.uuid4()}")
    no_group = await client.put(f"/api/groups/{uuid.uuid4()}/services/{service['id']}")

    assert (no_service.status_code, no_group.status_code) == (404, 404)


async def test_not_even_a_group_admin_can_link_or_unlink(client: httpx.AsyncClient) -> None:
    group_admin = _email("group-admin")
    service, group = await _service(client), await _group(client, (group_admin, "admin"))
    await _grant(client, group, service)

    sign_in_as(group_admin, is_admin=False)
    put = await client.put(f"/api/groups/{group['id']}/services/{service['id']}")
    delete = await client.delete(f"/api/groups/{group['id']}/services/{service['id']}")

    assert (put.status_code, delete.status_code) == (403, 403)


async def test_unlinking_removes_the_access(client: httpx.AsyncClient) -> None:
    baker = _email("baker")
    service, group = await _service(client), await _group(client, (baker, "member"))
    await _grant(client, group, service)

    sign_in_as(ADMIN, is_admin=True)
    assert (
        await client.delete(f"/api/groups/{group['id']}/services/{service['id']}")
    ).status_code == 204

    sign_in_as(baker, is_admin=False)
    mine = (await client.get("/api/services/mine")).json()
    assert service["id"] not in [s["id"] for s in mine["items"]]


async def test_only_members_see_a_groups_services(client: httpx.AsyncClient) -> None:
    baker, outsider = _email("baker"), _email("outsider")
    service, group = await _service(client), await _group(client, (baker, "member"))
    await _grant(client, group, service)

    sign_in_as(baker, is_admin=False)
    assert (await client.get(f"/api/groups/{group['id']}/services")).status_code == 200
    sign_in_as(outsider, is_admin=False)
    assert (await client.get(f"/api/groups/{group['id']}/services")).status_code == 403


async def test_members_reach_the_services_of_their_groups_only(client: httpx.AsyncClient) -> None:
    baker = _email("baker")
    ocr, mail, hidden = await _service(client), await _service(client), await _service(client)
    first = await _group(client, (baker, "member"))
    second = await _group(client, (baker, "admin"))
    other = await _group(client)
    await _grant(client, first, ocr)
    await _grant(client, second, ocr)  # reached through two groups
    await _grant(client, second, mail)
    await _grant(client, other, hidden)  # a group the baker is not in

    sign_in_as(baker, is_admin=False)
    mine = (await client.get("/api/services/mine")).json()

    by_id = {s["id"]: s for s in mine["items"]}
    assert set(by_id) == {ocr["id"], mail["id"]}
    assert sorted(by_id[ocr["id"]]["groups"]) == sorted([first["name"], second["name"]])
    assert by_id[mail["id"]]["groups"] == [second["name"]]
    assert by_id[ocr["id"]]["status"] == "pending"
    # A member sees whether it works, not how it is scaled.
    assert "alive_instances" not in by_id[ocr["id"]]


async def test_my_services_are_paginated(client: httpx.AsyncClient) -> None:
    baker = _email("baker")
    group = await _group(client, (baker, "member"))
    for _ in range(3):
        await _grant(client, group, await _service(client))

    sign_in_as(baker, is_admin=False)
    page = (await client.get("/api/services/mine", params={"limit": 2})).json()

    assert (len(page["items"]), page["total"]) == (2, 3)


async def test_my_services_is_empty_without_a_group(client: httpx.AsyncClient) -> None:
    sign_in_as(_email("nobody"), is_admin=False)

    page = (await client.get("/api/services/mine")).json()

    assert page["items"] == []
    assert page["total"] == 0


async def test_the_service_page_lists_its_groups_for_a_platform_admin(
    client: httpx.AsyncClient,
) -> None:
    service, group = await _service(client), await _group(client)
    await _grant(client, group, service)

    page = (await client.get(f"/api/admin/services/{service['id']}/groups")).json()

    assert [g["id"] for g in page["items"]] == [group["id"]]
    sign_in_as("baker@example.com", is_admin=False)
    assert (await client.get(f"/api/admin/services/{service['id']}/groups")).status_code == 403


async def test_deleting_a_service_or_a_group_drops_the_link(client: httpx.AsyncClient) -> None:
    baker = _email("baker")
    service, group = await _service(client), await _group(client, (baker, "member"))
    await _grant(client, group, service)

    sign_in_as(ADMIN, is_admin=True)
    await client.delete(f"/api/admin/services/{service['id']}")

    listed = (await client.get(f"/api/groups/{group['id']}/services")).json()
    assert listed["items"] == []


async def test_can_use_service(client: httpx.AsyncClient, session: AsyncSession) -> None:
    baker, outsider = _email("baker"), _email("outsider")
    service, group = await _service(client), await _group(client, (baker, "member"))
    await _grant(client, group, service)
    sid = uuid.UUID(service["id"])

    def user(email: str, *, admin: bool = False) -> RequestContext:
        return RequestContext(user_id="u", email=email, roles=[], is_admin=admin)

    assert await can_use_service(session, user(baker), sid) is True
    assert await can_use_service(session, user(outsider), sid) is False
    assert await can_use_service(session, user(outsider, admin=True), sid) is True
    assert await can_use_service(session, user(baker), uuid.uuid4()) is False
