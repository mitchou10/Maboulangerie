"""workers register their own service; keys are no longer tied to one

Revision ID: f1a7c2e90d34
Revises: e5b8c3a0f7d1
Create Date: 2026-12-03 17:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "f1a7c2e90d34"
down_revision: str | None = "e5b8c3a0f7d1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "worker_keys",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("label", sa.String(), server_default="", nullable=False),
        sa.Column("service_name", sa.String(), nullable=True),
        sa.Column("prefix", sa.String(), nullable=False),
        sa.Column("key_hash", sa.String(), nullable=False, unique=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    # A key made for a service keeps working for that service, by name.
    op.execute(
        """
        INSERT INTO worker_keys
            (id, label, service_name, prefix, key_hash, revoked_at, last_used_at, created_at)
        SELECT k.id, k.label, s.name, k.prefix, k.key_hash, k.revoked_at, k.last_used_at,
               k.created_at
        FROM service_api_keys k JOIN services s ON s.id = k.service_id
        """
    )
    op.drop_table("service_api_keys")

    op.drop_column("services", "desired_instances")

    op.drop_constraint("ux_service_instance", "service_instances", type_="unique")
    op.create_unique_constraint(
        "ux_service_instances_instance_id", "service_instances", ["instance_id"]
    )


def downgrade() -> None:
    op.drop_constraint("ux_service_instances_instance_id", "service_instances", type_="unique")
    op.create_unique_constraint(
        "ux_service_instance", "service_instances", ["service_id", "instance_id"]
    )
    op.add_column(
        "services",
        sa.Column("desired_instances", sa.Integer(), server_default="1", nullable=False),
    )
    op.create_table(
        "service_api_keys",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "service_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("services.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("label", sa.String(), server_default="", nullable=False),
        sa.Column("prefix", sa.String(), nullable=False),
        sa.Column("key_hash", sa.String(), nullable=False, unique=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_service_api_keys_service_id", "service_api_keys", ["service_id"])
    # Only keys limited to a service can go back; the unrestricted ones have no service to join.
    op.execute(
        """
        INSERT INTO service_api_keys
            (id, service_id, label, prefix, key_hash, revoked_at, last_used_at, created_at)
        SELECT k.id, s.id, k.label, k.prefix, k.key_hash, k.revoked_at, k.last_used_at,
               k.created_at
        FROM worker_keys k JOIN services s ON lower(s.name) = lower(k.service_name)
        """
    )
    op.drop_table("worker_keys")
