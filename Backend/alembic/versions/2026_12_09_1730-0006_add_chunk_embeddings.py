"""add chunk embeddings

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-09 17:30:00

"""

from collections.abc import Sequence

import pgvector.sqlalchemy
import sqlalchemy as sa

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Normally created by docker/postgres/init.sql; repeated here so any database (tests, managed
    # Postgres) gets it. Requires a role allowed to create extensions.
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.add_column(
        "document_chunks", sa.Column("embedding", pgvector.sqlalchemy.Vector(dim=1536), nullable=True)
    )
    op.add_column("document_chunks", sa.Column("embedding_model", sa.String(length=100), nullable=True))
    # Approximate nearest-neighbour index for cosine similarity search.
    op.create_index(
        "ix_document_chunks_embedding_hnsw",
        "document_chunks",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )


def downgrade() -> None:
    op.drop_index("ix_document_chunks_embedding_hnsw", table_name="document_chunks")
    op.drop_column("document_chunks", "embedding_model")
    op.drop_column("document_chunks", "embedding")
