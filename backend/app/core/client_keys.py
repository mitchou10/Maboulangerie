"""API keys of people and groups: creating them, and turning one into the caller's identity.

A personal key acts as its owner (never as a platform admin, whatever they are). A group key is the
group's service account: it has no email, only the group's services and the group's rate limit.
"""

from datetime import timedelta
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import email_index
from app.core.registry import CLIENT_KEY_PREFIX, LAST_USED_REFRESH, generate_api_key, now
from app.models.service import ApiKey


async def create_client_key(
    db: AsyncSession,
    *,
    label: str,
    expires_in_seconds: int | None,
    group_id: UUID | None = None,
    owner_email: str | None = None,
) -> tuple[ApiKey, str]:
    """Returns the stored key and the full secret, which exists nowhere else."""
    key, prefix, key_hash = generate_api_key(CLIENT_KEY_PREFIX)
    record = ApiKey(
        label=label,
        group_id=group_id,
        owner_email=owner_email,
        owner_email_index=email_index(owner_email) if owner_email else None,
        prefix=prefix,
        key_hash=key_hash,
        expires_at=(
            None if expires_in_seconds is None else now() + timedelta(seconds=expires_in_seconds)
        ),
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return record, key


async def context_from_client_key(db: AsyncSession, raw_key: str):
    """The caller a key stands for; 401 if it is unknown, revoked or expired."""
    from app.core.registry import hash_api_key
    from app.core.security.factory import RequestContext

    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid, revoked or expired API key"
    )
    key = (
        await db.execute(select(ApiKey).where(ApiKey.key_hash == hash_api_key(raw_key)))
    ).scalar_one_or_none()
    current = now()
    if (
        key is None
        or key.revoked_at is not None
        or (key.expires_at is not None and key.expires_at <= current)
    ):
        raise unauthorized
    if key.last_used_at is None or current - key.last_used_at > LAST_USED_REFRESH:
        await db.execute(update(ApiKey).where(ApiKey.id == key.id).values(last_used_at=current))
        await db.commit()
    return RequestContext(
        user_id=f"api-key:{key.id}",
        email=key.owner_email or "",
        roles=[],
        is_admin=False,
        group_id=str(key.group_id) if key.group_id else None,
        via_api_key=True,
    )
