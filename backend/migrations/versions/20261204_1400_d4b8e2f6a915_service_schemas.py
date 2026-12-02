"""a service declares its input and output as JSON Schema

Revision ID: d4b8e2f6a915
Revises: c9f2a7e31b84
Create Date: 2026-12-04 14:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "d4b8e2f6a915"
down_revision: str | None = "c9f2a7e31b84"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("services", sa.Column("input_schema", postgresql.JSONB(), nullable=True))
    op.add_column("services", sa.Column("output_schema", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("services", "output_schema")
    op.drop_column("services", "input_schema")
