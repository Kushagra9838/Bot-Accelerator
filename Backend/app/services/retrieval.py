"""Semantic search over a bot's documents. Used by the admin test search and, later, chat."""

import uuid
from dataclasses import dataclass

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, UpstreamError
from app.models import Document, DocumentChunk, DocumentStatus
from app.schemas.bot import BotConfig
from app.services import embeddings
from app.services.bots import get_bot
from app.services.provider_keys import get_decrypted_key


@dataclass
class SearchHit:
    chunk: DocumentChunk
    filename: str
    similarity: float


@dataclass
class SearchResult:
    hits: list[SearchHit]
    embedding_model: str
    top_k: int
    min_similarity: float


async def search_bot(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    bot_id: uuid.UUID,
    query: str,
    *,
    top_k: int | None = None,
    min_similarity: float | None = None,
) -> SearchResult:
    """Top-k chunks most similar to `query`, using the bot's saved RAG settings unless overridden."""
    bot = await get_bot(db, tenant_id, bot_id)
    rag = BotConfig.model_validate(bot.config).rag
    top_k = top_k if top_k is not None else rag.top_k
    min_similarity = min_similarity if min_similarity is not None else rag.min_similarity
    provider = rag.embedding_provider
    label = embeddings.PROVIDER_LABELS[provider]

    api_key = await get_decrypted_key(db, tenant_id, provider)
    if api_key is None:
        raise ConflictError(f"Add a {label} API key for this tenant to search with {label} embeddings")
    await db.commit()  # don't hold a transaction open during the API call
    try:
        query_vector = await embeddings.get_embedder(provider, api_key).embed_query(query)
        embeddings.validate_vectors([query_vector], 1)
    except embeddings.EmbeddingError as e:
        raise UpstreamError(str(e)) from e

    model = embeddings.model_id(provider)
    # With a bot filter, let the HNSW index keep scanning until it finds k matches (pgvector >= 0.8).
    await db.execute(text("SET LOCAL hnsw.iterative_scan = relaxed_order"))
    distance = DocumentChunk.embedding.cosine_distance(query_vector)
    rows = await db.execute(
        select(DocumentChunk, Document.filename, distance.label("distance"))
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(
            DocumentChunk.bot_id == bot_id,
            DocumentChunk.embedding_model == model,
            Document.status == DocumentStatus.READY,
        )
        .order_by(distance)
        .limit(top_k)
    )
    hits = [SearchHit(chunk, filename, 1 - float(dist)) for chunk, filename, dist in rows]
    hits = sorted(
        (h for h in hits if h.similarity >= min_similarity), key=lambda h: h.similarity, reverse=True
    )
    await db.commit()
    return SearchResult(hits, model, top_k, min_similarity)
