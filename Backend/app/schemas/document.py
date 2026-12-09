import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models import DocumentStatus


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    bot_id: uuid.UUID
    filename: str
    file_type: str
    size_bytes: int
    status: DocumentStatus
    error: str | None
    page_count: int | None
    char_count: int | None
    chunk_count: int
    processed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ChunkRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    chunk_index: int
    page: int | None
    section: str | None
    char_count: int
    content: str
