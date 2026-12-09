"""partition document chunks by bot, store halfvec embeddings

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-09 18:30:00

Rebuilds document_chunks as a table hash-partitioned by bot_id (32 partitions), so a
search only touches one partition and its own HNSW index. Embeddings become halfvec
(16-bit floats): half the memory and disk, with negligible effect on similarity.
Existing rows are copied across.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PARTITIONS = 32


def upgrade() -> None:
    # Move the old table and its index-backed names out of the way.
    op.execute("ALTER TABLE document_chunks RENAME TO document_chunks_old")
    for name in (
        "pk_document_chunks",
        "uq_document_chunks_document_id_chunk_index",
        "ix_document_chunks_bot_id",
        "ix_document_chunks_document_id",
        "ix_document_chunks_embedding_hnsw",
    ):
        op.execute(f"ALTER INDEX {name} RENAME TO {name}_old")

    # The partition key (bot_id) must be part of every primary key / unique constraint.
    op.execute(
        """
        CREATE TABLE document_chunks (
            id uuid NOT NULL,
            bot_id uuid NOT NULL,
            document_id uuid NOT NULL,
            chunk_index integer NOT NULL,
            content text NOT NULL,
            char_count integer NOT NULL,
            page integer,
            section text,
            embedding halfvec(1536),
            embedding_model varchar(100),
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT pk_document_chunks PRIMARY KEY (id, bot_id),
            CONSTRAINT uq_document_chunks_bot_id_document_id_chunk_index UNIQUE (bot_id, document_id, chunk_index),
            CONSTRAINT fk_document_chunks_bot_id_bots FOREIGN KEY (bot_id) REFERENCES bots (id) ON DELETE CASCADE,
            CONSTRAINT fk_document_chunks_document_id_documents
                FOREIGN KEY (document_id) REFERENCES documents (id) ON DELETE CASCADE
        ) PARTITION BY HASH (bot_id)
        """
    )
    for i in range(PARTITIONS):
        op.execute(
            f"CREATE TABLE document_chunks_p{i} PARTITION OF document_chunks "
            f"FOR VALUES WITH (MODULUS {PARTITIONS}, REMAINDER {i})"
        )

    op.execute(
        """
        INSERT INTO document_chunks
            (id, bot_id, document_id, chunk_index, content, char_count, page, section,
             embedding, embedding_model, created_at)
        SELECT id, bot_id, document_id, chunk_index, content, char_count, page, section,
               embedding::halfvec(1536), embedding_model, created_at
        FROM document_chunks_old
        """
    )
    op.execute("DROP TABLE document_chunks_old")

    # Indexes on the parent are created on every partition.
    op.execute("CREATE INDEX ix_document_chunks_document_id ON document_chunks (document_id)")
    # Exact search for small bots reads only that bot's rows through this index.
    op.execute(
        "CREATE INDEX ix_document_chunks_bot_id_embedding_model ON document_chunks (bot_id, embedding_model)"
    )
    # Approximate search for large bots.
    op.execute(
        "CREATE INDEX ix_document_chunks_embedding_hnsw ON document_chunks USING hnsw (embedding halfvec_cosine_ops)"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE document_chunks RENAME TO document_chunks_partitioned")
    for name in (
        "pk_document_chunks",
        "uq_document_chunks_bot_id_document_id_chunk_index",
        "ix_document_chunks_document_id",
        "ix_document_chunks_bot_id_embedding_model",
        "ix_document_chunks_embedding_hnsw",
    ):
        op.execute(f"ALTER INDEX {name} RENAME TO {name}_partitioned")
    op.execute(
        """
        CREATE TABLE document_chunks (
            id uuid NOT NULL,
            bot_id uuid NOT NULL,
            document_id uuid NOT NULL,
            chunk_index integer NOT NULL,
            content text NOT NULL,
            char_count integer NOT NULL,
            page integer,
            section text,
            embedding vector(1536),
            embedding_model varchar(100),
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT pk_document_chunks PRIMARY KEY (id),
            CONSTRAINT uq_document_chunks_document_id_chunk_index UNIQUE (document_id, chunk_index),
            CONSTRAINT fk_document_chunks_bot_id_bots FOREIGN KEY (bot_id) REFERENCES bots (id) ON DELETE CASCADE,
            CONSTRAINT fk_document_chunks_document_id_documents
                FOREIGN KEY (document_id) REFERENCES documents (id) ON DELETE CASCADE
        )
        """
    )
    op.execute(
        """
        INSERT INTO document_chunks
        SELECT id, bot_id, document_id, chunk_index, content, char_count, page, section,
               embedding::vector(1536), embedding_model, created_at
        FROM document_chunks_partitioned
        """
    )
    op.execute("DROP TABLE document_chunks_partitioned")
    op.execute("CREATE INDEX ix_document_chunks_bot_id ON document_chunks (bot_id)")
    op.execute("CREATE INDEX ix_document_chunks_document_id ON document_chunks (document_id)")
    op.execute(
        "CREATE INDEX ix_document_chunks_embedding_hnsw ON document_chunks USING hnsw (embedding vector_cosine_ops)"
    )
