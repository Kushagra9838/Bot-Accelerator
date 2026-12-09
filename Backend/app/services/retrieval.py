"""Semantic search over a bot's documents. Used by the admin test search and, later, chat.

Strategy is chosen automatically from the bot's size:
- exact: bots with at most `rag_exact_search_max_chunks` embedded chunks. Compares the query
  with every one of the bot's vectors (read via the bot_id index). Always finds the true top-k;
  fast because it only reads one bot's rows in one partition.
- hnsw: larger bots use the approximate HNSW index of their partition, with iterative scans so
  filtering by bot still returns k results.
"""

import re
import uuid
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import and_, func, literal, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import ConflictError, UpstreamError
from app.models import Document, DocumentChunk, DocumentStatus
from app.schemas.bot import BotConfig
from app.services import embeddings, query_cache
from app.services.bots import get_bot
from app.services.provider_keys import get_decrypted_key

Strategy = Literal["exact", "hnsw"]


@dataclass
class SearchHit:
    chunk: DocumentChunk
    filename: str
    similarity: float  # cosine similarity to the question (0..1)
    keyword_match: bool = False  # also matched by keyword search (hybrid only)
    exact_match: bool = False  # contains an identifier from the question, e.g. "LT2622" or "RAV4"
    score: float = 0.0  # ranking score: similarity, or the fused rank score in hybrid mode
    context: str | None = None  # hit plus neighbouring chunks, when context_window > 0


@dataclass
class SearchResult:
    hits: list[SearchHit]
    embedding_model: str
    top_k: int
    min_similarity: float
    strategy: Strategy
    searched_chunks: int
    cached_query: bool
    hybrid: bool
    context_window: int


# Words too common to be useful as keywords. Meaning-based matching covers the rest.
_STOPWORDS = set(
    "a an and are as at be but by can could do does for from had has have how i if in into is it its me my "
    "no not of on or our so than that the their them then there these they this to us was we were what when "
    "where which who why will with would you your".split()
)
_RRF_K = 60  # standard reciprocal rank fusion constant


def keyword_query(text: str) -> str | None:
    """OR-query of the question's distinctive words, e.g. "rav4 | xle | lt2622". None if nothing useful."""
    words = []
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        if word not in _STOPWORDS and (len(word) > 1 or word.isdigit()) and word not in words:
            words.append(word)
    return " | ".join(words[:32]) or None


def identifier_query(text: str) -> str | None:
    """OR-query of identifier-like words (containing a digit: "lt2622", "rav4", "gr86", "2027").

    Only these may bypass the similarity threshold. Ordinary words ("stock", "price") appear in
    many chunks, so they only boost ranking and never let an unrelated chunk through.
    """
    words = []
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        if any(c.isdigit() for c in word) and len(word) > 1 and word not in words:
            words.append(word)
    return " | ".join(words[:32]) or None


async def _embed_query(
    tenant_id: uuid.UUID, provider: str, api_key: str, query: str
) -> tuple[list[float], bool]:
    model = embeddings.model_id(provider)
    cached = await query_cache.get(tenant_id, model, query)
    if cached is not None and len(cached) == embeddings.EMBEDDING_DIMENSIONS:
        return cached, True
    try:
        vector = await embeddings.get_embedder(provider, api_key).embed_query(query)
        embeddings.validate_vectors([vector], 1)
    except embeddings.EmbeddingError as e:
        raise UpstreamError(str(e)) from e
    await query_cache.put(tenant_id, model, query, vector)
    return vector, False


async def _embedded_chunk_count(db: AsyncSession, bot_id: uuid.UUID) -> int:
    # Documents is a small table; summing its counters is far cheaper than counting chunk rows.
    total = await db.scalar(
        select(func.coalesce(func.sum(Document.chunk_count), 0)).where(
            Document.bot_id == bot_id, Document.status == DocumentStatus.READY
        )
    )
    return int(total or 0)


async def search_bot(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    bot_id: uuid.UUID,
    query: str,
    *,
    top_k: int | None = None,
    min_similarity: float | None = None,
    hybrid_search: bool | None = None,
    context_window: int | None = None,
) -> SearchResult:
    """Top-k chunks most similar to `query`, using the bot's saved RAG settings unless overridden."""
    bot = await get_bot(db, tenant_id, bot_id)
    rag = BotConfig.model_validate(bot.config).rag
    top_k = top_k if top_k is not None else rag.top_k
    min_similarity = min_similarity if min_similarity is not None else rag.min_similarity
    hybrid = hybrid_search if hybrid_search is not None else rag.hybrid_search
    window = context_window if context_window is not None else rag.context_window
    provider = rag.embedding_provider
    label = embeddings.PROVIDER_LABELS[provider]
    model = embeddings.model_id(provider)

    api_key = await get_decrypted_key(db, tenant_id, provider)
    if api_key is None:
        raise ConflictError(f"Add a {label} API key for this tenant to search with {label} embeddings")
    searched = await _embedded_chunk_count(db, bot_id)
    await db.commit()  # don't hold a transaction open during the API call

    query_vector, cached = await _embed_query(tenant_id, provider, api_key, query)

    strategy: Strategy = "exact" if searched <= settings.rag_exact_search_max_chunks else "hnsw"
    if strategy == "exact":
        # Rule out the HNSW index scan: Postgres reads the bot's rows through the bot_id index
        # (a bitmap scan) and ranks them exactly.
        await db.execute(text("SET LOCAL enable_indexscan = off"))
    else:
        # Keep scanning the index until k rows for this bot are found, within a bounded budget.
        await db.execute(text("SET LOCAL hnsw.iterative_scan = relaxed_order"))
        await db.execute(text(f"SET LOCAL hnsw.ef_search = {max(int(settings.rag_hnsw_ef_search), top_k)}"))
        await db.execute(text(f"SET LOCAL hnsw.max_scan_tuples = {int(settings.rag_hnsw_max_scan_tuples)}"))

    candidates = max(top_k * 4, 20) if hybrid else top_k
    distance = DocumentChunk.embedding.cosine_distance(query_vector)
    in_bot = (
        DocumentChunk.bot_id == bot_id,  # prunes to this bot's partition
        DocumentChunk.embedding_model == model,  # never mix models; unembedded rows excluded
    )
    vector_rows = (
        await db.execute(
            select(DocumentChunk, distance.label("distance"))
            .where(*in_bot)
            .order_by(distance)
            .limit(candidates)
        )
    ).all()

    keyword_rows = []
    tsquery_text = keyword_query(query) if hybrid else None
    if tsquery_text:
        tsquery = func.to_tsquery("simple", tsquery_text)
        rank = func.ts_rank_cd(DocumentChunk.search_tsv, tsquery)
        ident_text = identifier_query(query)
        exact = (
            DocumentChunk.search_tsv.op("@@")(func.to_tsquery("simple", ident_text))
            if ident_text
            else literal(False)
        )
        keyword_rows = (
            await db.execute(
                select(DocumentChunk, distance.label("distance"), exact.label("exact"))
                .where(*in_bot, DocumentChunk.search_tsv.op("@@")(tsquery))
                .order_by(rank.desc())
                .limit(candidates)
            )
        ).all()

    chunks: dict[uuid.UUID, DocumentChunk] = {}
    similarity: dict[uuid.UUID, float] = {}
    for chunk, dist, *_ in [*vector_rows, *keyword_rows]:
        chunks[chunk.id] = chunk
        similarity[chunk.id] = 1 - float(dist)
    keyword_ids = {row[0].id for row in keyword_rows}
    exact_ids = {row[0].id for row in keyword_rows if row[2]}

    if hybrid:
        # Reciprocal rank fusion: reward chunks ranked well by either method, most of all by both.
        score: dict[uuid.UUID, float] = {}
        for ranked in (vector_rows, keyword_rows):
            for position, (chunk, *_) in enumerate(ranked, start=1):
                score[chunk.id] = score.get(chunk.id, 0.0) + 1 / (_RRF_K + position)
        # A chunk containing an identifier from the question is kept even below the threshold.
        eligible = [cid for cid in chunks if similarity[cid] >= min_similarity or cid in exact_ids]
        ranked_ids = sorted(eligible, key=lambda cid: score[cid], reverse=True)[:top_k]
    else:
        score = similarity
        eligible = [cid for cid in chunks if similarity[cid] >= min_similarity]
        ranked_ids = sorted(eligible, key=lambda cid: similarity[cid], reverse=True)[:top_k]

    hits = [
        SearchHit(
            chunks[cid],
            "",
            similarity[cid],
            keyword_match=cid in keyword_ids,
            exact_match=cid in exact_ids,
            score=score[cid],
        )
        for cid in ranked_ids
    ]
    if hits:
        filenames = dict(
            (
                await db.execute(
                    select(Document.id, Document.filename).where(
                        Document.id.in_({h.chunk.document_id for h in hits})
                    )
                )
            ).all()
        )
        for hit in hits:
            hit.filename = filenames.get(hit.chunk.document_id, "")
        if window > 0:
            await _attach_context(db, bot_id, hits, window)
    await db.commit()
    return SearchResult(hits, model, top_k, min_similarity, strategy, searched, cached, hybrid, window)


async def _attach_context(db: AsyncSession, bot_id: uuid.UUID, hits: list[SearchHit], window: int) -> None:
    """Adds each hit's neighbouring chunks (same document, chunk_index ± window) as `context`."""
    ranges = [
        and_(
            DocumentChunk.document_id == hit.chunk.document_id,
            DocumentChunk.chunk_index.between(hit.chunk.chunk_index - window, hit.chunk.chunk_index + window),
        )
        for hit in hits
    ]
    rows = await db.execute(
        select(DocumentChunk.document_id, DocumentChunk.chunk_index, DocumentChunk.content).where(
            DocumentChunk.bot_id == bot_id, or_(*ranges)
        )
    )
    by_position = {(doc_id, index): content for doc_id, index, content in rows}
    for hit in hits:
        start, doc_id = hit.chunk.chunk_index - window, hit.chunk.document_id
        parts = [
            by_position[(doc_id, i)]
            for i in range(start, hit.chunk.chunk_index + window + 1)
            if (doc_id, i) in by_position
        ]
        hit.context = "\n\n".join(parts)
