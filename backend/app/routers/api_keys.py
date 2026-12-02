"""A person's own API keys: they act as that person (never as a platform admin) and are managed
from the browser session, never with a key. A group's keys live under /api/groups/{id}/api-keys."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.client_keys import create_client_key
from app.core.crypto import email_index
from app.core.pagination import Page, PaginationDep, paginate
from app.core.registry import now
from app.core.security.factory import RequestContext, get_current_user
from app.db import get_db
from app.models.service import ApiKey
from app.schemas.services import ApiKeyCreate, ApiKeyCreated, ApiKeyRead

CurrentUser = Annotated[RequestContext, Depends(get_current_user)]
DbSession = Annotated[AsyncSession, Depends(get_db)]


def require_session(user: CurrentUser) -> RequestContext:
    """Keys are managed by a signed-in person, so a leaked key can't mint new ones."""
    if user.via_api_key:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="API keys can't manage API keys"
        )
    return user


router = APIRouter(prefix="/me/api-keys", tags=["API keys"])
Session = Annotated[RequestContext, Depends(require_session)]


@router.post("", response_model=ApiKeyCreated, status_code=status.HTTP_201_CREATED)
async def create_my_key(payload: ApiKeyCreate, user: Session, db: DbSession) -> ApiKeyCreated:
    """The full key is in this answer only: it can't be retrieved afterwards."""
    record, key = await create_client_key(
        db,
        label=payload.label,
        expires_in_seconds=payload.expires_in_seconds,
        owner_email=user.email,
    )
    return ApiKeyCreated(**ApiKeyRead.model_validate(record).model_dump(), key=key)


@router.get("", response_model=Page[ApiKeyRead])
async def list_my_keys(user: Session, db: DbSession, page: PaginationDep) -> Page[ApiKeyRead]:
    keys, total = await paginate(
        db,
        select(ApiKey)
        .where(ApiKey.owner_email_index == email_index(user.email))
        .order_by(ApiKey.created_at.desc(), ApiKey.id),
        page,
        scalars=True,
    )
    return Page[ApiKeyRead](items=keys, total=total, limit=page.limit, offset=page.offset)


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_my_key(key_id: UUID, user: Session, db: DbSession) -> None:
    key = await db.get(ApiKey, key_id)
    if key is None or key.owner_email_index != email_index(user.email):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Key not found")
    if key.revoked_at is None:
        key.revoked_at = now()
        await db.commit()
