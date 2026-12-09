"""add keyword search to document chunks

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-09 19:30:00

A generated tsvector of section + content, kept up to date by Postgres, with a GIN index.
Uses the 'simple' text search configuration (lowercasing, no stemming or stop words) so
identifiers such as "RAV4", "XLE" or "LT2622" match exactly; meaning-based matching is the
vector side's job.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE document_chunks ADD COLUMN search_tsv tsvector "
        "GENERATED ALWAYS AS (to_tsvector('simple'::regconfig, coalesce(section, '') || ' ' || content)) STORED"
    )
    op.execute("CREATE INDEX ix_document_chunks_search_tsv ON document_chunks USING gin (search_tsv)")


def downgrade() -> None:
    op.execute("DROP INDEX ix_document_chunks_search_tsv")
    op.execute("ALTER TABLE document_chunks DROP COLUMN search_tsv")
