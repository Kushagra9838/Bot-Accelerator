import asyncio
import hashlib
import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, InvalidInputError, NotFoundError
from app.core.storage import get_storage
from app.models import Bot, Document, DocumentChunk, DocumentStatus
from app.schemas.bot import BotConfig
from app.services import embeddings
from app.services.auth import Principal
from app.services.bots import get_bot
from app.services.chunking import chunk_document
from app.services.document_extraction import (
    CONTENT_TYPES,
    ExtractionError,
    UnsupportedFileError,
    clean_filename,
    detect_file_type,
    extract,
)
from app.services.provider_keys import get_decrypted_key

logger = logging.getLogger(__name__)


def _storage_key(doc: Document) -> str:
    # Never derived from the user's filename.
    return f"tenants/{doc.tenant_id}/bots/{doc.bot_id}/documents/{doc.id}/original.{doc.file_type}"


async def upload_document(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    bot_id: uuid.UUID,
    filename: str | None,
    data: bytes,
    by: Principal,
) -> Document:
    await get_bot(db, tenant_id, bot_id)
    name = clean_filename(filename)
    try:
        file_type = detect_file_type(name, data)
    except UnsupportedFileError as e:
        raise InvalidInputError(str(e)) from e

    sha256 = hashlib.sha256(data).hexdigest()
    existing = await db.scalar(
        select(Document.filename).where(Document.bot_id == bot_id, Document.sha256 == sha256)
    )
    if existing:
        raise ConflictError(f"This file is already uploaded to this bot as “{existing}”")

    doc = Document(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        bot_id=bot_id,
        filename=name,
        file_type=file_type,
        content_type=CONTENT_TYPES[file_type],
        size_bytes=len(data),
        sha256=sha256,
        status=DocumentStatus.UPLOADED,
        **by.stamp("uploaded_by"),
    )
    doc.storage_key = _storage_key(doc)

    storage = get_storage()
    await storage.put(doc.storage_key, data, doc.content_type)
    db.add(doc)
    try:
        await db.commit()
    except IntegrityError:
        # Lost a race with an identical upload; don't leave the object behind.
        await db.rollback()
        await storage.delete(doc.storage_key)
        raise ConflictError("This file is already uploaded to this bot")
    await db.refresh(doc)
    return doc


async def list_documents(db: AsyncSession, tenant_id: uuid.UUID, bot_id: uuid.UUID) -> list[Document]:
    await get_bot(db, tenant_id, bot_id)
    rows = await db.scalars(
        select(Document).where(Document.bot_id == bot_id).order_by(Document.created_at.desc())
    )
    return list(rows)


async def get_document(
    db: AsyncSession, tenant_id: uuid.UUID, bot_id: uuid.UUID, document_id: uuid.UUID
) -> Document:
    await get_bot(db, tenant_id, bot_id)
    doc = await db.scalar(select(Document).where(Document.id == document_id, Document.bot_id == bot_id))
    if doc is None:
        raise NotFoundError("Document not found")
    return doc


async def list_chunks(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    bot_id: uuid.UUID,
    document_id: uuid.UUID,
    *,
    limit: int,
    offset: int,
) -> tuple[list[DocumentChunk], int]:
    await get_document(db, tenant_id, bot_id, document_id)
    query = select(DocumentChunk).where(
        DocumentChunk.bot_id == bot_id, DocumentChunk.document_id == document_id
    )
    total = await db.scalar(select(func.count()).select_from(query.subquery()))
    rows = await db.scalars(query.order_by(DocumentChunk.chunk_index).limit(limit).offset(offset))
    return list(rows), total or 0


async def mark_for_reprocessing(
    db: AsyncSession, tenant_id: uuid.UUID, bot_id: uuid.UUID, document_id: uuid.UUID
) -> Document:
    doc = await get_document(db, tenant_id, bot_id, document_id)
    if doc.status == DocumentStatus.PROCESSING:
        raise ConflictError("This document is already being processed")
    doc.status = DocumentStatus.UPLOADED
    doc.error = None
    await db.commit()
    await db.refresh(doc)
    return doc


async def delete_document(
    db: AsyncSession, tenant_id: uuid.UUID, bot_id: uuid.UUID, document_id: uuid.UUID
) -> None:
    doc = await get_document(db, tenant_id, bot_id, document_id)
    key = doc.storage_key
    await db.delete(doc)  # chunks cascade
    await db.commit()
    await _delete_object(key)


async def _delete_object(key: str) -> None:
    try:
        await get_storage().delete(key)
    except Exception:
        # The DB row is gone either way; an orphaned object can be cleaned up later.
        logger.exception("Failed to delete stored object %s", key)


async def process_document(db: AsyncSession, document_id: uuid.UUID) -> None:
    """Extracts and chunks a document. Called by the background worker."""
    doc = await db.get(Document, document_id)
    if doc is None:
        return  # deleted before the job ran
    doc.status = DocumentStatus.PROCESSING
    doc.error = None
    await db.commit()

    try:
        data = await get_storage().get(doc.storage_key)
        sections, page_count = await asyncio.to_thread(extract, doc.file_type, data)
        chunks: list[DocumentChunk] = []
        # Word and Markdown files carry reliable headings; PDFs and plain text are chunked by size.
        headings = doc.file_type in ("docx", "md")
        bot = await db.get(Bot, doc.bot_id)
        rag = BotConfig.model_validate(bot.config if bot else {}).rag
        await db.commit()
        for section in sections:
            for chunk in chunk_document(
                section.text, headings=headings, size=rag.chunk_size, overlap=rag.chunk_overlap
            ):
                chunks.append(
                    DocumentChunk(
                        document_id=doc.id,
                        bot_id=doc.bot_id,
                        chunk_index=len(chunks),
                        content=chunk.content,
                        char_count=len(chunk.content),
                        page=section.page,
                        section=chunk.section,
                    )
                )
        if not chunks:
            raise ExtractionError(
                "No text could be extracted. Scanned PDFs (images of text) aren't supported yet."
            )

        await db.execute(
            delete(DocumentChunk).where(
                DocumentChunk.bot_id == doc.bot_id, DocumentChunk.document_id == doc.id
            )
        )
        db.add_all(chunks)
        doc.page_count = page_count
        doc.char_count = sum(len(s.text) for s in sections)
        doc.chunk_count = len(chunks)
        # Save the extracted text first: if embedding fails, "View text" still works and reprocess retries.
        await db.commit()

        await _embed_chunks(db, doc, chunks)
        doc.status = DocumentStatus.READY
        doc.processed_at = datetime.now(UTC)
        await db.commit()
    except embeddings.EmbeddingError as e:
        await _mark_failed(db, document_id, str(e), keep_chunks=True)
    except ExtractionError as e:
        await _mark_failed(db, document_id, str(e))
    except Exception:
        logger.exception("Processing document %s failed", document_id)
        await _mark_failed(db, document_id, "Processing failed unexpectedly. Try reprocessing the document.")


async def _embed_chunks(db: AsyncSession, doc: Document, chunks: list[DocumentChunk]) -> None:
    """Embeds chunks with the bot's embedding provider and the tenant's own key."""
    bot = await db.get(Bot, doc.bot_id)
    provider = ((bot.config if bot else {}).get("rag") or {}).get("embedding_provider", "openai")
    label = embeddings.PROVIDER_LABELS[provider]
    api_key = await get_decrypted_key(db, doc.tenant_id, provider)
    await db.commit()  # don't hold a transaction open during the API calls
    if api_key is None:
        raise embeddings.EmbeddingError(
            f"Text extracted, but this tenant has no {label} API key for embeddings. Add it, then reprocess."
        )
    vectors = await embeddings.get_embedder(provider, api_key).embed_documents(
        [(c.section, c.content) for c in chunks]
    )
    embeddings.validate_vectors(vectors, len(chunks))
    model = embeddings.model_id(provider)
    for chunk, vector in zip(chunks, vectors, strict=True):
        chunk.embedding = vector
        chunk.embedding_model = model


async def _mark_failed(
    db: AsyncSession, document_id: uuid.UUID, message: str, *, keep_chunks: bool = False
) -> None:
    await db.rollback()
    doc = await db.get(Document, document_id)
    if doc is None:
        return
    doc.status = DocumentStatus.FAILED
    doc.error = message
    if not keep_chunks:
        doc.chunk_count = 0
        await db.execute(
            delete(DocumentChunk).where(
                DocumentChunk.bot_id == doc.bot_id, DocumentChunk.document_id == document_id
            )
        )
    await db.commit()


async def requeue_bot_documents(db: AsyncSession, bot_id: uuid.UUID) -> list[uuid.UUID]:
    """Marks all of a bot's documents for reprocessing (e.g. after its embedding provider changed)."""
    docs = list(await db.scalars(select(Document).where(Document.bot_id == bot_id)))
    for doc in docs:
        doc.status = DocumentStatus.UPLOADED
        doc.error = None
    await db.commit()
    return [doc.id for doc in docs]


async def purge_deleted_bot_documents(db: AsyncSession) -> int:
    """Removes documents (rows, chunks and stored files) of bots that were deleted. Returns the count."""
    docs = list(
        await db.scalars(
            select(Document).join(Bot, Bot.id == Document.bot_id).where(Bot.deleted_at.is_not(None))
        )
    )
    for doc in docs:
        await db.delete(doc)
    await db.commit()
    for doc in docs:
        await _delete_object(doc.storage_key)
    return len(docs)
