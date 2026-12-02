"""What a worker calls (through the SDK) to say it exists and that it is still alive.

Authenticated by a worker key (``X-API-Key``). The worker names its service when it registers: the
service is created if it does not exist yet, and the backend gives the instance its id. A key
limited to one service can only register, heartbeat and remove instances of that one. An expired
key can no longer register, but the heartbeat of the instances it enrolled goes on.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.registry import (
    ALIVE_TTL_SECONDS,
    HEARTBEAT_INTERVAL_SECONDS,
    forget_cutoff,
    now,
)
from app.core.service_auth import CallingKey, key_allows
from app.core.service_queue import ensure_queue_is_free
from app.db import get_db
from app.models.service import Service, ServiceInstance
from app.schemas.services import HeartbeatRequest, RegisterRequest, RegisterResponse

router = APIRouter(prefix="/registry", tags=["Registry (workers)"])

DbSession = Annotated[AsyncSession, Depends(get_db)]


def _check_contract(service: Service, payload: RegisterRequest) -> None:
    """A worker may declare the contract of a service that has none, never replace one that is set
    (an admin removes it first): workers of one service must agree on what it takes and gives."""
    for field in ("input_schema", "params_schema", "output_schema"):
        declared, current = getattr(payload, field), getattr(service, field)
        if declared is not None and current is not None and declared != current:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"The {field} differs from the one declared for '{service.name}'",
            )


async def _get_or_create_service(payload: RegisterRequest, db: AsyncSession) -> Service:
    name = payload.service.strip()

    async def find() -> Service | None:
        return (
            await db.execute(select(Service).where(func.lower(Service.name) == name.lower()))
        ).scalar_one_or_none()

    queue = payload.queue.strip()
    service = await find()
    # A queue is owned by one service, and a service keeps the queue it first declared.
    await ensure_queue_is_free(db, queue, service=service)
    if service is not None and service.queue and service.queue.lower() != queue.lower():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"The service '{service.name}' already uses the queue '{service.queue}'",
        )
    if service is not None:
        _check_contract(service, payload)
    if service is None:
        db.add(
            Service(
                name=name,
                description=payload.description,
                queue=queue,
                input_schema=payload.input_schema,
                params_schema=payload.params_schema,
                output_schema=payload.output_schema,
            )
        )
        try:
            await db.flush()
        except IntegrityError:
            # Another worker created it a moment ago: use theirs.
            await db.rollback()
            service = await find()
        else:
            service = await find()
    else:
        service.queue = service.queue or queue
        service.input_schema = service.input_schema or payload.input_schema
        service.params_schema = service.params_schema or payload.params_schema
        service.output_schema = service.output_schema or payload.output_schema
        if not service.description and payload.description:
            # Never overwrite a description an admin wrote: only fill an empty one.
            service.description = payload.description
    assert service is not None
    return service


@router.post("/register", response_model=RegisterResponse)
async def register(payload: RegisterRequest, key: CallingKey, db: DbSession) -> RegisterResponse:
    """Registers an instance of ``payload.service``, creating the service if needed.

    Idempotent for an ``instance_id`` the backend already gave: it refreshes that instance (a
    restart, or a worker that was forgotten while it was cut off).
    """
    if key.expires_at is not None and key.expires_at <= now():
        # Only registering is cut off: instances this key enrolled keep their heartbeat.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="This worker key has expired"
        )
    if not key_allows(key, payload.service):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This key is not allowed to register this service",
        )
    service = await _get_or_create_service(payload, db)
    current = now()

    instance_id = payload.instance_id or str(uuid.uuid4())
    owner = await db.scalar(
        select(ServiceInstance.service_id).where(ServiceInstance.instance_id == instance_id)
    )
    if owner is not None and owner != service.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This instance id belongs to another service",
        )

    # Crashed workers never deregister: sweep this service's forgotten instances here.
    await db.execute(
        delete(ServiceInstance).where(
            ServiceInstance.service_id == service.id,
            ServiceInstance.last_heartbeat_at < forget_cutoff(),
        )
    )
    insertion = insert(ServiceInstance).values(
        service_id=service.id,
        instance_id=instance_id,
        version=payload.version,
        info=payload.info,
        started_at=current,
        last_heartbeat_at=current,
    )
    await db.execute(
        insertion.on_conflict_do_update(
            index_elements=[ServiceInstance.instance_id],
            set_={
                "version": insertion.excluded.version,
                "info": insertion.excluded.info,
                "started_at": current,
                "last_heartbeat_at": current,
            },
        )
    )
    await db.execute(
        update(Service)
        .where(Service.id == service.id, Service.registered_at.is_(None))
        .values(registered_at=current)
    )
    await db.commit()
    return RegisterResponse(
        service=service.name,
        instance_id=instance_id,
        heartbeat_interval_seconds=HEARTBEAT_INTERVAL_SECONDS,
        alive_ttl_seconds=ALIVE_TTL_SECONDS,
    )


async def _own_instance_id(instance_id: str, key: CallingKey, db: AsyncSession) -> str | None:
    """The instance if it exists and this key may act on its service (else None, never a hint)."""
    row = (
        await db.execute(
            select(ServiceInstance.instance_id, Service.name)
            .join(Service, Service.id == ServiceInstance.service_id)
            .where(ServiceInstance.instance_id == instance_id)
        )
    ).first()
    if row is None or not key_allows(key, row.name):
        return None
    return row.instance_id


@router.post("/heartbeat", status_code=status.HTTP_204_NO_CONTENT)
async def heartbeat(payload: HeartbeatRequest, key: CallingKey, db: DbSession) -> Response:
    """404 when the instance is unknown (forgotten or never registered): the SDK registers again."""
    if await _own_instance_id(payload.instance_id, key, db) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown instance")
    await db.execute(
        update(ServiceInstance)
        .where(ServiceInstance.instance_id == payload.instance_id)
        .values(last_heartbeat_at=now())
    )
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/instances/{instance_id}", status_code=status.HTTP_204_NO_CONTENT)
async def deregister(instance_id: str, key: CallingKey, db: DbSession) -> None:
    """A worker shutting down cleanly says so, so it stops counting right away."""
    if await _own_instance_id(instance_id, key, db) is not None:
        await db.execute(delete(ServiceInstance).where(ServiceInstance.instance_id == instance_id))
        await db.commit()
