"""add services registry

Revision ID: c4a1e7d92b60
Revises: b7c2d9f41a3e
Create Date: 2026-12-03 10:00:00.000000

"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "c4a1e7d92b60"
down_revision: str | None = "b7c2d9f41a3e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OCR_DESCRIPTION = (
    "Extraction de texte à partir de documents scannés ou de photos (factures, bons de livraison)."
)


def upgrade() -> None:
    services = op.create_table(
        "services",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("desired_instances", sa.Integer(), server_default="1", nullable=False),
        sa.Column("registered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ux_services_lower_name", "services", [sa.text("lower(name)")], unique=True)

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

    op.create_table(
        "service_instances",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "service_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("services.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("instance_id", sa.String(), nullable=False),
        sa.Column("version", sa.String(), server_default="", nullable=False),
        sa.Column("info", postgresql.JSONB(), server_default="{}", nullable=False),
        sa.Column(
            "started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "last_heartbeat_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("service_id", "instance_id", name="ux_service_instance"),
    )
    op.create_index("ix_service_instances_service_id", "service_instances", ["service_id"])
    op.create_index(
        "ix_service_instances_last_heartbeat_at", "service_instances", ["last_heartbeat_at"]
    )

    # The catalogue used to be a hardcoded list in the router: keep the OCR entry so the public
    # /api/services (and the landing page) stay as they were.
    op.bulk_insert(
        services,
        [
            {
                "id": uuid.uuid4(),
                "name": "OCR",
                "description": OCR_DESCRIPTION,
                "desired_instances": 1,
            }
        ],
    )


def downgrade() -> None:
    op.drop_table("service_instances")
    op.drop_table("service_api_keys")
    op.drop_index("ux_services_lower_name", table_name="services")
    op.drop_table("services")
