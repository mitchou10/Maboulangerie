"""A queue belongs to one service: two services on the same queue would take each other's tasks."""

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.service import Service


async def ensure_queue_is_free(
    db: AsyncSession, queue: str, *, service: Service | None = None
) -> None:
    """409 if another service than `service` already owns `queue` (case-insensitive)."""
    owner = (
        await db.execute(select(Service.name).where(func.lower(Service.queue) == queue.lower()))
    ).scalar_one_or_none()
    if owner is not None and (service is None or owner.lower() != service.name.lower()):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"The queue '{queue}' already belongs to the service '{owner}'",
        )
