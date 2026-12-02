"""no service exists until a worker registers it

The registry used to start with an "OCR" row, kept from the old hardcoded catalogue. A service now
appears when a worker registers for it, so that row is removed - but only where nothing ever used
it (no worker registered, no queue, no group linked), never a service that is really in use.

Revision ID: a2e5c8d1f630
Revises: f6c3d9a2b185
Create Date: 2026-12-05 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a2e5c8d1f630"
down_revision: str | None = "f6c3d9a2b185"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        sa.text(
            """
            DELETE FROM services s
            WHERE s.name = 'OCR'
              AND s.registered_at IS NULL
              AND s.queue IS NULL
              AND NOT EXISTS (SELECT 1 FROM group_services g WHERE g.service_id = s.id)
              AND NOT EXISTS (SELECT 1 FROM service_instances i WHERE i.service_id = s.id)
              AND NOT EXISTS (SELECT 1 FROM service_tasks t WHERE t.service_id = s.id)
              AND NOT EXISTS (SELECT 1 FROM tasks k WHERE k.service_id = s.id)
            """
        )
    )


def downgrade() -> None:
    # The seeded row is not put back: a service exists once a worker has registered it.
    pass
