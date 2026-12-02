"""add rate limits to groups and user_groups

Revision ID: b7c2d9f41a3e
Revises: 491d5e7e0b8a
Create Date: 2026-12-02 19:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b7c2d9f41a3e"
down_revision: str | None = "491d5e7e0b8a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("groups", sa.Column("rate_limit", sa.Integer(), nullable=True))
    op.add_column("user_groups", sa.Column("rate_limit", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("user_groups", "rate_limit")
    op.drop_column("groups", "rate_limit")
