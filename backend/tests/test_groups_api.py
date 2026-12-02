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
    assert {m["email"] for m in members.json()} == {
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
    } in (response.json())


async def test_mine_is_empty_for_someone_in_no_group(client: httpx.AsyncClient) -> None:
    _sign_in_as(f"nobody-{uuid.uuid4()}@example.com", is_admin=False)

    response = await client.get("/api/groups/mine")

    assert response.status_code == 200
    assert response.json() == []
