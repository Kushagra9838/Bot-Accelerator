import uuid
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints


class SearchRequest(BaseModel):
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
    # Override the bot's saved settings, e.g. to try values before saving them.
    top_k: Annotated[int, Field(ge=1, le=20)] | None = None
    min_similarity: Annotated[float, Field(ge=0.0, le=1.0)] | None = None


class SearchHitRead(BaseModel):
    document_id: uuid.UUID
    filename: str
    chunk_index: int
    page: int | None
    section: str | None
    content: str
    similarity: float


class SearchResponse(BaseModel):
    results: list[SearchHitRead]
    embedding_model: str
    top_k: int
    min_similarity: float
