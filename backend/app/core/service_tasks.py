"""The kinds of task a service runs (declared by its workers), and the contracts they carry."""

from collections import defaultdict
from collections.abc import Iterable
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.service import Service, ServiceTask
from app.schemas.services import TaskDefinition, TaskDefinitionRead

SCHEMA_FIELDS = ("input_schema", "params_schema", "output_schema")


async def definitions_of(
    db: AsyncSession, service_ids: Iterable[UUID]
) -> dict[UUID, list[TaskDefinitionRead]]:
    """The tasks of each service, by name, in one query."""
    found: dict[UUID, list[TaskDefinitionRead]] = defaultdict(list)
    ids = list(service_ids)
    if ids:
        rows = await db.execute(
            select(ServiceTask)
            .where(ServiceTask.service_id.in_(ids))
            .order_by(ServiceTask.name, ServiceTask.id)
        )
        for task in rows.scalars():
            found[task.service_id].append(TaskDefinitionRead.model_validate(task))
    return found


async def find_definition(db: AsyncSession, service_id: UUID, name: str) -> ServiceTask | None:
    return (
        await db.execute(
            select(ServiceTask).where(
                ServiceTask.service_id == service_id, func.lower(ServiceTask.name) == name.lower()
            )
        )
    ).scalar_one_or_none()


async def declare_tasks(db: AsyncSession, service: Service, declared: list[TaskDefinition]) -> None:
    """Adds the tasks a worker declares. A task already known keeps its contract: a worker may fill
    what is missing, never replace what is set (an admin removes it first), so that the workers of
    a service agree on what each task takes and gives. 409 otherwise."""
    for definition in declared:
        current = await find_definition(db, service.id, definition.name)
        if current is None:
            db.add(
                ServiceTask(
                    service_id=service.id,
                    name=definition.name,
                    description=definition.description,
                    input_schema=definition.input_schema,
                    params_schema=definition.params_schema,
                    output_schema=definition.output_schema,
                )
            )
            continue
        for field in SCHEMA_FIELDS:
            wanted, existing = getattr(definition, field), getattr(current, field)
            if wanted is not None and existing is not None and wanted != existing:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"The {field} of the task '{current.name}' differs from the one declared "
                        f"for the service '{service.name}'"
                    ),
                )
            if existing is None:
                setattr(current, field, wanted)
        # Never overwrite a description an admin wrote: only fill an empty one.
        if not current.description and definition.description:
            current.description = definition.description
