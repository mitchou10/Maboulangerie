"""api keys for people and groups

Revision ID: b3e6d1a94c58
Revises: a8d3f5b21c77
Create Date: 2026-12-04 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "b3e6d1a94c58"
down_revision: str | None = "a8d3f5b21c77"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "api_keys",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("label", sa.String(), nullable=False, server_default=""),
        sa.Column(
            "group_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("groups.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("owner_email", sa.String(), nullable=True),
        sa.Column("owner_email_index", sa.String(), nullable=True),
        sa.Column("prefix", sa.String(), nullable=False),
        sa.Column("key_hash", sa.String(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "(group_id IS NULL) <> (owner_email_index IS NULL)", name="ck_api_keys_one_owner"
        ),
        sa.UniqueConstraint("key_hash"),
    )
    op.create_index("ix_api_keys_group_id", "api_keys", ["group_id"])
    op.create_index("ix_api_keys_owner_email_index", "api_keys", ["owner_email_index"])


def downgrade() -> None:
    op.drop_index("ix_api_keys_owner_email_index", table_name="api_keys")
    op.drop_index("ix_api_keys_group_id", table_name="api_keys")
    op.drop_table("api_keys")
