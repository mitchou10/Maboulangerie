import uuid

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security.factory import get_current_user
from app.main import app
from app.models.service import ApiKey
from tests.helpers import sign_in_as

pytestmark = pytest.mark.anyio

ADMIN = "platform-admin@example.com"


def _email(label: str) -> str:
    return f"{label}-{uuid.uuid4()}@example.com"


def _use_key(key: str) -> dict:
    """Stop faking a signed-in person: the key alone identifies the caller."""
    app.dependency_overrides.pop(get_current_user, None)
    return {"X-API-Key": key}


async def _group(client: httpx.AsyncClient, *members: tuple[str, str]) -> dict:
    sign_in_as(ADMIN, is_admin=True)
    group = (await client.post("/api/groups", json={"name": f"Group {uuid.uuid4()}"})).json()
    for email, role in members:
        await client.post(f"/api/groups/{group['id']}/members", json={"email": email, "role": role})
    return group


async def _service_for(client: httpx.AsyncClient, group: dict) -> dict:
    sign_in_as(ADMIN, is_admin=True)
    service = (
        await client.post("/api/admin/services", json={"name": f"svc-{uuid.uuid4()}"})
    ).json()
    await client.put(f"/api/groups/{group['id']}/services/{service['id']}")
    return service


async def test_personal_key_acts_as_its_owner(client: httpx.AsyncClient) -> None:
    baker = _email("baker")
    group = await _group(client, (baker, "member"))
    service = await _service_for(client, group)

    sign_in_as(baker, is_admin=False)
    created = await client.post("/api/me/api-keys", json={"label": "laptop"})
    assert created.status_code == 201
    key = created.json()["key"]
    assert key.startswith("mbc_")

    mine = await client.get("/api/services/mine", headers=_use_key(key))
    assert mine.status_code == 200
    assert [s["id"] for s in mine.json()["items"]] == [service["id"]]


async def test_personal_key_is_never_a_platform_admin(client: httpx.AsyncClient) -> None:
    sign_in_as(ADMIN, is_admin=True)
    key = (await client.post("/api/me/api-keys", json={})).json()["key"]
    response = await client.get("/api/groups", headers=_use_key(key))
    assert response.status_code == 403


async def test_secret_is_shown_once_and_stored_hashed(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    baker = _email("baker")
    sign_in_as(baker, is_admin=False)
    created = (await client.post("/api/me/api-keys", json={})).json()
    listed = (await client.get("/api/me/api-keys")).json()["items"]
    assert [k["id"] for k in listed] == [created["id"]]
    assert "key" not in listed[0]
    stored = await session.scalar(select(ApiKey).where(ApiKey.id == uuid.UUID(created["id"])))
    assert stored is not None
    assert created["key"] not in (stored.key_hash, stored.prefix)


async def test_people_only_see_and_revoke_their_own_keys(client: httpx.AsyncClient) -> None:
    sign_in_as(_email("a"), is_admin=False)
    key = (await client.post("/api/me/api-keys", json={})).json()

    sign_in_as(_email("b"), is_admin=False)
    assert (await client.get("/api/me/api-keys")).json()["total"] == 0
    assert (await client.delete(f"/api/me/api-keys/{key['id']}")).status_code == 404


async def test_revoked_and_expired_keys_are_refused(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    sign_in_as(_email("baker"), is_admin=False)
    revoked = (await client.post("/api/me/api-keys", json={})).json()
    assert (await client.delete(f"/api/me/api-keys/{revoked['id']}")).status_code == 204
    expired = (await client.post("/api/me/api-keys", json={})).json()
    await session.execute(
        ApiKey.__table__.update()
        .where(ApiKey.id == uuid.UUID(expired["id"]))
        .values(expires_at=ApiKey.created_at)
    )
    await session.commit()

    for key in (revoked["key"], expired["key"], "mbc_unknown"):
        response = await client.get("/api/services/mine", headers=_use_key(key))
        assert response.status_code == 401


async def test_default_validity_is_30_days_and_never_is_allowed(client: httpx.AsyncClient) -> None:
    sign_in_as(_email("baker"), is_admin=False)
    default = (await client.post("/api/me/api-keys", json={})).json()
    forever = (await client.post("/api/me/api-keys", json={"expires_in_seconds": None})).json()
    assert default["expires_at"] is not None
    assert forever["expires_at"] is None
    assert (
        await client.post("/api/me/api-keys", json={"expires_in_seconds": 5})
    ).status_code == 422


async def test_a_key_cannot_create_keys(client: httpx.AsyncClient) -> None:
    sign_in_as(_email("baker"), is_admin=False)
    key = (await client.post("/api/me/api-keys", json={})).json()["key"]
    response = await client.post("/api/me/api-keys", json={}, headers=_use_key(key))
    assert response.status_code == 403


async def test_group_key_reaches_only_its_groups_services(client: httpx.AsyncClient) -> None:
    group = await _group(client)
    other = await _group(client)
    service = await _service_for(client, group)
    await _service_for(client, other)

    sign_in_as(ADMIN, is_admin=True)
    created = await client.post(f"/api/groups/{group['id']}/api-keys", json={"label": "ci"})
    assert created.status_code == 201

    mine = await client.get("/api/services/mine", headers=_use_key(created.json()["key"]))
    assert mine.status_code == 200
    assert [s["id"] for s in mine.json()["items"]] == [service["id"]]
    assert mine.json()["items"][0]["groups"] == [group["name"]]


async def test_group_keys_are_managed_by_the_group_admin_only(client: httpx.AsyncClient) -> None:
    boss, baker, outsider = _email("boss"), _email("baker"), _email("outsider")
    group = await _group(client, (boss, "admin"), (baker, "member"))
    url = f"/api/groups/{group['id']}/api-keys"

    sign_in_as(boss, is_admin=False)
    key = (await client.post(url, json={})).json()
    assert (await client.get(url)).json()["total"] == 1

    for email in (baker, outsider):
        sign_in_as(email, is_admin=False)
        assert (await client.post(url, json={})).status_code == 403
        assert (await client.get(url)).status_code == 403
        assert (await client.delete(f"{url}/{key['id']}")).status_code == 403

    sign_in_as(boss, is_admin=False)
    assert (await client.delete(f"{url}/{key['id']}")).status_code == 204
    response = await client.get("/api/services/mine", headers=_use_key(key["key"]))
    assert response.status_code == 401


async def test_group_key_cannot_manage_anything(client: httpx.AsyncClient) -> None:
    group = await _group(client)
    sign_in_as(ADMIN, is_admin=True)
    key = (await client.post(f"/api/groups/{group['id']}/api-keys", json={})).json()["key"]
    headers = _use_key(key)
    assert (
        await client.post(f"/api/groups/{group['id']}/api-keys", json={}, headers=headers)
    ).status_code == 403
    assert (
        await client.get(f"/api/groups/{group['id']}/members", headers=headers)
    ).status_code == 403


async def test_group_key_draws_on_the_group_rate_limit(client: httpx.AsyncClient) -> None:
    group = await _group(client)
    sign_in_as(ADMIN, is_admin=True)
    await client.patch(f"/api/groups/{group['id']}/rate-limit", json={"rate_limit": 2})
    key = (await client.post(f"/api/groups/{group['id']}/api-keys", json={})).json()["key"]
    headers = _use_key(key)
    # /groups/mine is rate limited with the group's budget, and works for the service account.
    codes = [(await client.get("/api/groups/mine", headers=headers)).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
