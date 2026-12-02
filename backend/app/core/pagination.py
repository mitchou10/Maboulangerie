"""Offset pagination shared by every list endpoint.

Usage in a router::

    @router.get("", response_model=Page[GroupRead])
    async def list_groups(page: PaginationDep, db: DbSession) -> Page[Group]:
        items, total = await paginate(db, select(Group).order_by(Group.name, Group.id), page)
        return Page(items=items, total=total, limit=page.limit, offset=page.offset)

The query must have a *total* ordering (add the primary key as a tie-breaker), otherwise rows can
repeat or vanish between two pages.
"""

from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import Depends, Query
from pydantic import BaseModel
from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

DEFAULT_LIMIT = 50
MAX_LIMIT = 100


@dataclass(frozen=True)
class PageParams:
    limit: int
    offset: int


def pagination_params(
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT, description="Items per page")] = DEFAULT_LIMIT,
    offset: Annotated[int, Query(ge=0, description="Items to skip")] = 0,
) -> PageParams:
    return PageParams(limit=limit, offset=offset)


PaginationDep = Annotated[PageParams, Depends(pagination_params)]


class Page[T](BaseModel):
    items: list[T]
    total: int
    limit: int
    offset: int


async def paginate(
    db: AsyncSession, stmt: Select, page: PageParams, *, scalars: bool = False
) -> tuple[list[Any], int]:
    """Runs `stmt` for one page, plus a count of all matching rows.

    `scalars=True` for a single-entity select (`select(Group)`): returns the entities, not rows.
    """
    total = await db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    result = await db.execute(stmt.limit(page.limit).offset(page.offset))
    items = list(result.scalars().all()) if scalars else list(result.all())
    return items, total or 0
