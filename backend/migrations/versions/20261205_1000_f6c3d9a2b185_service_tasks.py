"""a service declares the tasks it runs, each with its own contract

Revision ID: f6c3d9a2b185
Revises: e7a1c5b93f20
Create Date: 2026-12-05 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "f6c3d9a2b185"
down_revision: str | None = "e7a1c5b93f20"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# What the single, implicit task of a service becomes.
DEFAULT_TASK = "run"


def upgrade() -> None:
    op.create_table(
        "service_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "service_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("services.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("input_schema", postgresql.JSONB(), nullable=True),
        sa.Column("params_schema", postgresql.JSONB(), nullable=True),
        sa.Column("output_schema", postgresql.JSONB(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_service_tasks_service_id", "service_tasks", ["service_id"])
    op.create_index(
        "ux_service_tasks_name",
        "service_tasks",
        ["service_id", sa.text("lower(name)")],
        unique=True,
    )

    # A service that had a contract keeps it, as a task called "run"; the tasks already created
    # point at it.
    op.execute(
        sa.text(
            """
            INSERT INTO service_tasks
                (id, service_id, name, input_schema, params_schema, output_schema)
            SELECT gen_random_uuid(), id, :name, input_schema, params_schema, output_schema
            FROM services
            WHERE input_schema IS NOT NULL
               OR params_schema IS NOT NULL
               OR output_schema IS NOT NULL
            """
        ).bindparams(name=DEFAULT_TASK)
    )
    op.add_column("tasks", sa.Column("task_name", sa.String(), nullable=True))
    op.execute(sa.text("UPDATE tasks SET task_name = :name").bindparams(name=DEFAULT_TASK))
    op.alter_column("tasks", "task_name", nullable=False)

    op.drop_column("services", "output_schema")
    op.drop_column("services", "params_schema")
    op.drop_column("services", "input_schema")


def downgrade() -> None:
    op.add_column("services", sa.Column("input_schema", postgresql.JSONB(), nullable=True))
    op.add_column("services", sa.Column("params_schema", postgresql.JSONB(), nullable=True))
    op.add_column("services", sa.Column("output_schema", postgresql.JSONB(), nullable=True))
    # Back to one contract per service: the one of the task called "run", else the first by name.
    op.execute(
        """
        UPDATE services s SET
            input_schema = t.input_schema,
            params_schema = t.params_schema,
            output_schema = t.output_schema
        FROM (
            SELECT DISTINCT ON (service_id) service_id, input_schema, params_schema, output_schema
            FROM service_tasks
            ORDER BY service_id, (lower(name) = 'run') DESC, name
        ) t
        WHERE t.service_id = s.id
        """
    )
    op.drop_column("tasks", "task_name")
    op.drop_index("ux_service_tasks_name", table_name="service_tasks")
    op.drop_index("ix_service_tasks_service_id", table_name="service_tasks")
    op.drop_table("service_tasks")
