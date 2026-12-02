"""a service is either a celery service or a simple one (a broker queue)

Revision ID: b5d8e1f4a273
Revises: a2e5c8d1f630
Create Date: 2026-12-06 09:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b5d8e1f4a273"
down_revision: str | None = "a2e5c8d1f630"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Every existing service has Celery workers.
    op.add_column(
        "services",
        sa.Column("type", sa.String(), nullable=False, server_default="celery"),
    )


def downgrade() -> None:
    op.drop_column("services", "type")
