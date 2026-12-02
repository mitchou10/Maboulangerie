"""Authentication of a worker: a worker key, optionally limited to one service by name."""

from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.registry import CLIENT_KEY_PREFIX, LAST_USED_REFRESH, hash_api_key, now
from app.db import get_db
from app.models.service import WorkerKey


async def get_calling_key(
    db: Annotated[AsyncSession, Depends(get_db)],
    x_api_key: Annotated[str | None, Header(description="A worker key (mbk_...)")] = None,
) -> WorkerKey:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing API key"
    )
    if not x_api_key:
        raise unauthorized
    if x_api_key.startswith(CLIENT_KEY_PREFIX):
        # The other kind of key, easy to mix up: say so rather than a bare "invalid".
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="This is an API key (mbc_...), not a worker key: make a worker key "
            "(mbk_...) in the administration",
        )
    key = (
        await db.execute(select(WorkerKey).where(WorkerKey.key_hash == hash_api_key(x_api_key)))
    ).scalar_one_or_none()
    if key is None or key.revoked_at is not None:
        raise unauthorized
    current = now()
    if key.last_used_at is None or current - key.last_used_at > LAST_USED_REFRESH:
        await db.execute(
            update(WorkerKey).where(WorkerKey.id == key.id).values(last_used_at=current)
        )
        await db.commit()
    return key


def key_allows(key: WorkerKey, service_name: str) -> bool:
    """A key limited to a service only works for that service's name."""
    return key.service_name is None or key.service_name.lower() == service_name.lower()


CallingKey = Annotated[WorkerKey, Depends(get_calling_key)]
