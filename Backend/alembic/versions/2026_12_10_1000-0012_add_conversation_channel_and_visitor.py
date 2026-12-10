"""add conversation channel and visitor id

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-10 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0012"
down_revision: str | Sequence[str] | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "conversations", sa.Column("channel", sa.String(length=20), server_default="api", nullable=False)
    )
    op.add_column("conversations", sa.Column("visitor_id", sa.String(length=64), nullable=True))
    op.create_check_constraint(
        op.f("ck_conversations_channel"), "conversations", "channel IN ('api', 'widget')"
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(op.f("ck_conversations_channel"), "conversations", type_="check")
    op.drop_column("conversations", "visitor_id")
    op.drop_column("conversations", "channel")
