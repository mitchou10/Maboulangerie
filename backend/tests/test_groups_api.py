import uuid
from collections.abc import AsyncGenerator

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import DatabaseSettings
from app.core.security.factory import RequestContext, get_current_user
from app.db import get_db
from app.main import app

pytestmark = pytest.mark.anyio


@pytest.fixture
async def session() -> AsyncGenerator[AsyncSession]:
    # Same reasoning as tests/test_models_group.py: a dedicated engine per test, not app.db's
    # module-level singleton, so pooled asyncpg connections don't outlive this test's event loop.
    engine = create_async_engine(DatabaseSettings().DATABASE_URL)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as db_session:
        yield db_session
    await engine.dispose()


@pytest.fixture
async def client(session: AsyncSession) -> AsyncGenerator[httpx.AsyncClient]:
    async def override_get_db() -> AsyncGenerator[AsyncSession]:
        yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as async_client:
        yield async_client
    del app.dependency_overrides[get_db]
    app.dependency_overrides.pop(get_current_user, None)


def _sign_in_as(email: str, *, is_admin: bool) -> None:
    app.dependency_overrides[get_current_user] = lambda: RequestContext(
        user_id=str(uuid.uuid4()),
        email=email,
        roles=["admin"] if is_admin else [],
        is_admin=is_admin,
    )


async def test_platform_admin_can_create_a_group(client: httpx.AsyncClient) -> None:
    _sign_in_as("platform-admin@example.com", is_admin=True)

    response = await client.post("/api/groups", json={"name": f"Group {uuid.uuid4()}"})

    assert response.status_code == 201
    body = response.json()
    assert body["description"] == ""
    assert "id" in body


async def test_non_admin_cannot_create_a_group(client: httpx.AsyncClient) -> None:
    _sign_in_as("baker@example.com", is_admin=False)

    response = await client.post("/api/groups", json={"name": f"Group {uuid.uuid4()}"})

    assert response.status_code == 403


async def test_platform_admin_can_add_a_member_with_any_role(client: httpx.AsyncClient) -> None:
    _sign_in_as("platform-admin@example.com", is_admin=True)
    group = (await client.post("/api/groups", json={"name": f"Group {uuid.uuid4()}"})).json()

    response = await client.post(
        f"/api/groups/{group['id']}/members",
        json={"email": "new-admin@example.com", "role": "admin"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "new-admin@example.com"
    assert body["role"] == "admin"


async def test_group_admin_can_add_a_member_with_the_role_they_choose(
    client: httpx.AsyncClient,
) -> None:
    _sign_in_as("platform-admin@example.com", is_admin=True)
    group = (await client.post("/api/groups", json={"name": f"Group {uuid.uuid4()}"})).json()
    await client.post(
        f"/api/groups/{group['id']}/members",
        json={"email": "group-admin@example.com", "role": "admin"},
    )

    # Switch identity: a regular user who happens to be this group's admin, not a platform admin.
    _sign_in_as("group-admin@example.com", is_admin=False)
    response = await client.post(
        f"/api/groups/{group['id']}/members",
        json={"email": "new-member@example.com", "role": "member"},
    )

    assert response.status_code == 201
    assert response.json()["role"] == "member"


async def test_a_plain_member_cannot_add_other_members(client: httpx.AsyncClient) -> None:
    _sign_in_as("platform-admin@example.com", is_admin=True)
    group = (await client.post("/api/groups", json={"name": f"Group {uuid.uuid4()}"})).json()
    await client.post(
        f"/api/groups/{group['id']}/members",
        json={"email": "plain-member@example.com", "role": "member"},
    )

    _sign_in_as("plain-member@example.com", is_admin=False)
    response = await client.post(
        f"/api/groups/{group['id']}/members",
        json={"email": "intruder@example.com", "role": "member"},
    )

    assert response.status_code == 403


async def test_group_admin_can_list_and_remove_members(client: httpx.AsyncClient) -> None:
    _sign_in_as("platform-admin@example.com", is_admin=True)
    group = (await client.post("/api/groups", json={"name": f"Group {uuid.uuid4()}"})).json()
    await client.post(
        f"/api/groups/{group['id']}/members",
        json={"email": "group-admin-2@example.com", "role": "admin"},
    )
    member = (
        await client.post(
            f"/api/groups/{group['id']}/members",
            json={"email": "removable@example.com", "role": "member"},
        )
    ).json()

    _sign_in_as("group-admin-2@example.com", is_admin=False)
    members = await client.get(f"/api/groups/{group['id']}/members")
    assert members.status_code == 200
    assert {m["email"] for m in members.json()["items"]} == {
        "group-admin-2@example.com",
        "removable@example.com",
    }

    deletion = await client.delete(f"/api/groups/{group['id']}/members/{member['id']}")
    assert deletion.status_code == 204


async def test_a_member_sees_their_own_groups_and_role(client: httpx.AsyncClient) -> None:
    _sign_in_as("platform-admin@example.com", is_admin=True)
    group = (await client.post("/api/groups", json={"name": f"Group {uuid.uuid4()}"})).json()
    await client.post(
        f"/api/groups/{group['id']}/members",
        json={"email": "member-view@example.com", "role": "member"},
    )

    _sign_in_as("member-view@example.com", is_admin=False)
    response = await client.get("/api/groups/mine")

    assert response.status_code == 200
    assert {
        "id": group["id"],
        "name": group["name"],
        "description": group["description"],
        "role": "member",
        "rate_limit": None,
        "group_rate_limit": None,
    } in response.json()["items"]


async def test_mine_is_empty_for_someone_in_no_group(client: httpx.AsyncClient) -> None:
    _sign_in_as(f"nobody-{uuid.uuid4()}@example.com", is_admin=False)

    response = await client.get("/api/groups/mine")

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "limit": 50, "offset": 0}


async def _group_with_members(
    client: httpx.AsyncClient, *emails_and_roles: tuple[str, str]
) -> dict:
    _sign_in_as("platform-admin@example.com", is_admin=True)
    group = (await client.post("/api/groups", json={"name": f"Group {uuid.uuid4()}"})).json()
    members = {}
    for email, role in emails_and_roles:
        response = await client.post(
            f"/api/groups/{group['id']}/members", json={"email": email, "role": role}
        )
        members[email] = response.json()["id"]
    return {"id": group["id"], "members": members}


def _unique(label: str) -> str:
    return f"{label}-{uuid.uuid4()}@example.com"


async def test_only_a_platform_admin_can_set_a_group_rate_limit(
    client: httpx.AsyncClient,
) -> None:
    group_admin = _unique("group-admin")
    group = await _group_with_members(client, (group_admin, "admin"))

    _sign_in_as(group_admin, is_admin=False)
    forbidden = await client.patch(f"/api/groups/{group['id']}/rate-limit", json={"rate_limit": 5})
    assert forbidden.status_code == 403

    _sign_in_as("platform-admin@example.com", is_admin=True)
    ok = await client.patch(f"/api/groups/{group['id']}/rate-limit", json={"rate_limit": 5})
    assert ok.status_code == 200
    assert ok.json()["rate_limit"] == 5

    cleared = await client.patch(f"/api/groups/{group['id']}/rate-limit", json={"rate_limit": None})
    assert cleared.json()["rate_limit"] is None


async def test_rate_limit_must_be_positive(client: httpx.AsyncClient) -> None:
    group = await _group_with_members(client)

    response = await client.patch(f"/api/groups/{group['id']}/rate-limit", json={"rate_limit": 0})

    assert response.status_code == 422


async def test_group_admin_sets_a_members_rate_limit_but_a_member_cannot(
    client: httpx.AsyncClient,
) -> None:
    group_admin, baker = _unique("group-admin"), _unique("baker")
    group = await _group_with_members(client, (group_admin, "admin"), (baker, "member"))
    url = f"/api/groups/{group['id']}/members/{group['members'][baker]}/rate-limit"

    _sign_in_as(baker, is_admin=False)
    assert (await client.patch(url, json={"rate_limit": 9})).status_code == 403

    _sign_in_as(group_admin, is_admin=False)
    response = await client.patch(url, json={"rate_limit": 9})
    assert response.status_code == 200
    assert response.json()["rate_limit"] == 9
    assert response.json()["email"] == baker


async def test_a_member_is_blocked_by_their_own_rate_limit(client: httpx.AsyncClient) -> None:
    group_admin, baker = _unique("group-admin"), _unique("baker")
    group = await _group_with_members(client, (group_admin, "admin"), (baker, "member"))
    _sign_in_as(group_admin, is_admin=False)
    await client.patch(
        f"/api/groups/{group['id']}/members/{group['members'][baker]}/rate-limit",
        json={"rate_limit": 2},
    )

    _sign_in_as(baker, is_admin=False)
    statuses = [(await client.get("/api/groups/mine")).status_code for _ in range(3)]

    assert statuses == [200, 200, 429]


async def test_the_group_limit_is_shared_and_caps_every_member(client: httpx.AsyncClient) -> None:
    first, second = _unique("first"), _unique("second")
    group = await _group_with_members(client, (first, "member"), (second, "member"))
    await client.patch(f"/api/groups/{group['id']}/rate-limit", json={"rate_limit": 3})

    _sign_in_as(first, is_admin=False)
    assert [(await client.get("/api/groups/mine")).status_code for _ in range(2)] == [200, 200]
    _sign_in_as(second, is_admin=False)
    assert (await client.get("/api/groups/mine")).status_code == 200

    blocked = await client.get("/api/groups/mine")
    assert blocked.status_code == 429
    assert blocked.json()["detail"] == "Group rate limit hit"
    assert int(blocked.headers["Retry-After"]) >= 1


async def test_a_members_own_limit_cannot_beat_the_groups(client: httpx.AsyncClient) -> None:
    group_admin, baker = _unique("group-admin"), _unique("baker")
    group = await _group_with_members(client, (group_admin, "admin"), (baker, "member"))
    # Member limit first: once the group's is set, the admin's own calls draw from it too.
    _sign_in_as(group_admin, is_admin=False)
    await client.patch(
        f"/api/groups/{group['id']}/members/{group['members'][baker]}/rate-limit",
        json={"rate_limit": 100},
    )
    _sign_in_as("platform-admin@example.com", is_admin=True)
    await client.patch(f"/api/groups/{group['id']}/rate-limit", json={"rate_limit": 1})

    _sign_in_as(baker, is_admin=False)
    statuses = [(await client.get("/api/groups/mine")).status_code for _ in range(2)]

    assert statuses == [200, 429]


async def test_without_any_limit_nothing_is_throttled(client: httpx.AsyncClient) -> None:
    baker = _unique("baker")
    await _group_with_members(client, (baker, "member"))

    _sign_in_as(baker, is_admin=False)
    statuses = {(await client.get("/api/groups/mine")).status_code for _ in range(10)}

    assert statuses == {200}


async def test_members_are_paginated_in_a_stable_order(client: httpx.AsyncClient) -> None:
    emails = [_unique(f"m{i}") for i in range(5)]
    group = await _group_with_members(client, *[(email, "member") for email in emails])
    url = f"/api/groups/{group['id']}/members"

    first = (await client.get(url, params={"limit": 2})).json()
    second = (await client.get(url, params={"limit": 2, "offset": 2})).json()
    last = (await client.get(url, params={"limit": 2, "offset": 4})).json()

    assert (first["total"], first["limit"], first["offset"]) == (5, 2, 0)
    assert [len(page["items"]) for page in (first, second, last)] == [2, 2, 1]
    # Creation order, no row repeated or skipped from one page to the next.
    assert [m["email"] for page in (first, second, last) for m in page["items"]] == emails


async def test_groups_list_is_paginated(client: httpx.AsyncClient) -> None:
    await _group_with_members(client)
    await _group_with_members(client)

    page = (await client.get("/api/groups", params={"limit": 1})).json()

    assert len(page["items"]) == 1
    assert page["total"] >= 2
    assert page["limit"] == 1


async def test_my_groups_total_counts_all_pages(client: httpx.AsyncClient) -> None:
    baker = _unique("baker")
    for _ in range(3):
        await _group_with_members(client, (baker, "member"))

    _sign_in_as(baker, is_admin=False)
    page = (await client.get("/api/groups/mine", params={"limit": 2})).json()

    assert (len(page["items"]), page["total"]) == (2, 3)


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": 101}, {"offset": -1}])
async def test_invalid_pagination_is_rejected(
    client: httpx.AsyncClient, params: dict[str, int]
) -> None:
    _sign_in_as("platform-admin@example.com", is_admin=True)

    response = await client.get("/api/groups", params=params)

    assert response.status_code == 422
