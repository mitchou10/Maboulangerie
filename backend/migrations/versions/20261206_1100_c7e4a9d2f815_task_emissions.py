"""what a worker measured of a task (energy, CO2, CPU, RAM, GPU) and the worker that ran it

Revision ID: c7e4a9d2f815
Revises: b5d8e1f4a273
Create Date: 2026-12-06 11:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "c7e4a9d2f815"
down_revision: str | None = "b5d8e1f4a273"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FLOATS = (
    "energy_kwh",
    "emissions_kg",
    "cpu_energy_kwh",
    "ram_energy_kwh",
    "gpu_energy_kwh",
    "cpu_utilisation_percent",
)


def upgrade() -> None:
    # All nullable: the tasks that exist, and those of a worker that doesn't measure, have no
    # measure (which is not a measure of zero).
    op.add_column("tasks", sa.Column("worker_instance", sa.String(), nullable=True))
    for name in FLOATS:
        op.add_column("tasks", sa.Column(name, sa.Float(), nullable=True))
    op.add_column("tasks", sa.Column("ram_peak_bytes", sa.BigInteger(), nullable=True))
    op.add_column("tasks", sa.Column("emissions_estimated", sa.Boolean(), nullable=True))
    op.add_column("tasks", sa.Column("emissions_details", postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("tasks", "emissions_details")
    op.drop_column("tasks", "emissions_estimated")
    op.drop_column("tasks", "ram_peak_bytes")
    for name in reversed(FLOATS):
        op.drop_column("tasks", name)
    op.drop_column("tasks", "worker_instance")
