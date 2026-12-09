"""create tenant provider keys

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-09 15:39:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tenant_provider_keys",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.String(length=20), nullable=False),
        sa.Column("ciphertext", sa.Text(), nullable=False),
        sa.Column("key_hint", sa.String(length=8), nullable=False),
        sa.Column("updated_by_admin_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "provider IN ('anthropic', 'openai', 'google')", name=op.f("ck_tenant_provider_keys_provider")
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name=op.f("fk_tenant_provider_keys_tenant_id_tenants"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_admin_id"],
            ["admins.id"],
            name=op.f("fk_tenant_provider_keys_updated_by_admin_id_admins"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tenant_provider_keys")),
        sa.UniqueConstraint("tenant_id", "provider", name=op.f("uq_tenant_provider_keys_tenant_id_provider")),
    )
    op.create_index(
        op.f("ix_tenant_provider_keys_tenant_id"), "tenant_provider_keys", ["tenant_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_tenant_provider_keys_tenant_id"), table_name="tenant_provider_keys")
    op.drop_table("tenant_provider_keys")
