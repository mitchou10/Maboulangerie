import uuid
from collections.abc import AsyncGenerator

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import DatabaseSettings
from app.core.crypto import email_index
from app.models import Group, GroupRole, UserGroup

pytestmark = pytest.mark.anyio


@pytest.fixture
async def session() -> AsyncGenerator[AsyncSession]:
    # A dedicated engine per test, not app.db's module-level singleton: its pooled asyncpg
    # connections can't survive being reused across the fresh event loop pytest-anyio gives
    # each test function.
    engine = create_async_engine(DatabaseSettings().DATABASE_URL)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as db_session:
        yield db_session
    await engine.dispose()


async def test_create_group_and_membership_round_trips_the_email(session: AsyncSession) -> None:
    group = Group(name=f"Group {uuid.uuid4()}", description="A test group")
    session.add(group)
    await session.flush()

    membership = UserGroup(
        group_id=group.id, email="person@example.com", email_index=email_index("person@example.com")
    )
    session.add(membership)
    await session.commit()

    stored = await session.get(UserGroup, membership.id)
    assert stored is not None
    assert stored.email == "person@example.com"
    assert stored.email_index == email_index("person@example.com")
    assert stored.role == GroupRole.MEMBER


async def test_deleting_a_group_cascades_to_its_memberships(session: AsyncSession) -> None:
    group = Group(name=f"Group {uuid.uuid4()}")
    session.add(group)
    await session.flush()
    membership = UserGroup(group_id=group.id, email="a@b.fr", email_index=email_index("a@b.fr"))
    session.add(membership)
    await session.commit()
    membership_id = membership.id

    await session.delete(group)
    await session.commit()
    session.expire_all()  # The DB cascade deleted the row; drop the stale cached object too.

    assert await session.get(UserGroup, membership_id) is None


async def test_a_member_can_be_added_as_a_group_admin(session: AsyncSession) -> None:
    group = Group(name=f"Group {uuid.uuid4()}")
    session.add(group)
    await session.flush()

    membership = UserGroup(
        group_id=group.id,
        email="admin@example.com",
        email_index=email_index("admin@example.com"),
        role=GroupRole.ADMIN,
    )
    session.add(membership)
    await session.commit()

    stored = await session.get(UserGroup, membership.id)
    assert stored is not None
    assert stored.role == GroupRole.ADMIN


async def test_same_email_cannot_join_a_group_twice(session: AsyncSession) -> None:
    group = Group(name=f"Group {uuid.uuid4()}")
    session.add(group)
    await session.flush()
    session.add(
        UserGroup(
            group_id=group.id, email="dup@example.com", email_index=email_index("dup@example.com")
        )
    )
    await session.commit()

    # Case-insensitive: the index, not the raw string, enforces uniqueness.
    session.add(
        UserGroup(
            group_id=group.id, email="DUP@example.com", email_index=email_index("dup@example.com")
        )
    )
    with pytest.raises(IntegrityError):
        await session.commit()
    await session.rollback()
