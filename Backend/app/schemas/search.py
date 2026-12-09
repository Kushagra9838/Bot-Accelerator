import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints


class SearchRequest(BaseModel):
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
    # Override the bot's saved settings, e.g. to try values before saving them.
    top_k: Annotated[int, Field(ge=1, le=20)] | None = None
    min_similarity: Annotated[float, Field(ge=0.0, le=1.0)] | None = None
    hybrid_search: bool | None = None
    context_window: Annotated[int, Field(ge=0, le=2)] | None = None


class SearchHitRead(BaseModel):
    document_id: uuid.UUID
    filename: str
    chunk_index: int
    page: int | None
    section: str | None
    content: str
    similarity: float
    keyword_match: bool  # also found by keyword search (hybrid); boosts ranking
    exact_match: (
        bool  # contains an identifier from the question (e.g. "LT2622"); kept even below the threshold
    )
    score: float  # what results are ranked by: similarity, or the fused score in hybrid mode
    context: str | None  # the hit with its neighbouring chunks (context_window > 0)


class SearchResponse(BaseModel):
    results: list[SearchHitRead]
    embedding_model: str
    top_k: int
    min_similarity: float
    strategy: Literal["exact", "hnsw"]  # exact for small bots, HNSW index for large ones
    searched_chunks: int
    cached_query: bool  # the question's embedding came from the cache (no provider call)
    hybrid: bool
    context_window: int
