"""allow xai provider keys

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-09 18:00:00

"""

from collections.abc import Sequence

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint(op.f("ck_tenant_provider_keys_provider"), "tenant_provider_keys", type_="check")
    op.create_check_constraint(
        op.f("ck_tenant_provider_keys_provider"),
        "tenant_provider_keys",
        "provider IN ('anthropic', 'openai', 'google', 'xai')",
    )


def downgrade() -> None:
    op.execute("DELETE FROM tenant_provider_keys WHERE provider = 'xai'")
    op.drop_constraint(op.f("ck_tenant_provider_keys_provider"), "tenant_provider_keys", type_="check")
    op.create_check_constraint(
        op.f("ck_tenant_provider_keys_provider"),
        "tenant_provider_keys",
        "provider IN ('anthropic', 'openai', 'google')",
    )
