import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, UploadFile, status

from app.api.deps import DbSession, Queue, TenantAccess, require_tenant_access
from app.core.config import settings
from app.schemas.common import Page
from app.schemas.document import ChunkRead, DocumentRead
from app.services import documents as document_service

router = APIRouter(
    prefix="/admin/tenants/{tenant_id}/bots/{bot_id}/documents",
    tags=["admin-documents"],
    dependencies=[Depends(require_tenant_access)],
)

_READ_CHUNK = 1024 * 1024


async def _read_limited(file: UploadFile, limit: int) -> bytes:
    data = bytearray()
    while chunk := await file.read(_READ_CHUNK):
        data += chunk
        if len(data) > limit:
            raise HTTPException(
                status.HTTP_413_CONTENT_TOO_LARGE, f"Files must be {settings.max_upload_mb} MB or smaller"
            )
    return bytes(data)


@router.post("", response_model=DocumentRead, status_code=status.HTTP_201_CREATED)
async def upload_document(
    tenant_id: uuid.UUID,
    bot_id: uuid.UUID,
    file: UploadFile,
    request: Request,
    by: TenantAccess,
    db: DbSession,
    queue: Queue,
):
    """Upload a PDF, .docx, .txt or .md file. Text extraction runs in the background."""
    limit = settings.max_upload_mb * 1024 * 1024
    # Reject obviously oversized requests before reading them (multipart overhead allowance: 64 KB).
    if int(request.headers.get("content-length") or 0) > limit + 64 * 1024:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE, f"Files must be {settings.max_upload_mb} MB or smaller"
        )
    data = await _read_limited(file, limit)
    doc = await document_service.upload_document(db, tenant_id, bot_id, file.filename, data, by)
    await queue.enqueue_job("process_document", str(doc.id))
    return doc


@router.get("", response_model=list[DocumentRead])
async def list_documents(tenant_id: uuid.UUID, bot_id: uuid.UUID, db: DbSession):
    return await document_service.list_documents(db, tenant_id, bot_id)


@router.get("/{document_id}", response_model=DocumentRead)
async def get_document(tenant_id: uuid.UUID, bot_id: uuid.UUID, document_id: uuid.UUID, db: DbSession):
    return await document_service.get_document(db, tenant_id, bot_id, document_id)


@router.get("/{document_id}/chunks", response_model=Page[ChunkRead])
async def list_chunks(
    tenant_id: uuid.UUID,
    bot_id: uuid.UUID,
    document_id: uuid.UUID,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    """Extracted text chunks, for checking what RAG will search."""
    items, total = await document_service.list_chunks(
        db, tenant_id, bot_id, document_id, limit=limit, offset=offset
    )
    return Page(items=items, total=total, limit=limit, offset=offset)


@router.post("/{document_id}/reprocess", response_model=DocumentRead, status_code=status.HTTP_202_ACCEPTED)
async def reprocess_document(
    tenant_id: uuid.UUID, bot_id: uuid.UUID, document_id: uuid.UUID, db: DbSession, queue: Queue
):
    doc = await document_service.mark_for_reprocessing(db, tenant_id, bot_id, document_id)
    await queue.enqueue_job("process_document", str(doc.id))
    return doc


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(tenant_id: uuid.UUID, bot_id: uuid.UUID, document_id: uuid.UUID, db: DbSession):
    """Deletes the document, its chunks and the stored file."""
    await document_service.delete_document(db, tenant_id, bot_id, document_id)
