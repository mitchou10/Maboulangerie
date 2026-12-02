"""worker keys can expire

Revision ID: a8d3f5b21c77
Revises: f1a7c2e90d34
Create Date: 2026-12-03 19:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a8d3f5b21c77"
down_revision: str | None = "f1a7c2e90d34"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Existing keys keep working: NULL = never expires.
    op.add_column("worker_keys", sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("worker_keys", "expires_at")
