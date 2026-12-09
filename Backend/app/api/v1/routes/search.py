import uuid

from fastapi import APIRouter, Depends

from app.api.deps import DbSession, get_current_admin
from app.schemas.search import SearchHitRead, SearchRequest, SearchResponse
from app.services import retrieval

router = APIRouter(
    prefix="/admin/tenants/{tenant_id}/bots/{bot_id}/search",
    tags=["admin-search"],
    dependencies=[Depends(get_current_admin)],
)


@router.post("", response_model=SearchResponse)
async def search(tenant_id: uuid.UUID, bot_id: uuid.UUID, body: SearchRequest, db: DbSession):
    """Test retrieval: the chunks this bot would use to answer `query`. Uses the tenant's API key."""
    result = await retrieval.search_bot(
        db, tenant_id, bot_id, body.query, top_k=body.top_k, min_similarity=body.min_similarity
    )
    return SearchResponse(
        results=[
            SearchHitRead(
                document_id=hit.chunk.document_id,
                filename=hit.filename,
                chunk_index=hit.chunk.chunk_index,
                page=hit.chunk.page,
                section=hit.chunk.section,
                content=hit.chunk.content,
                similarity=round(hit.similarity, 4),
            )
            for hit in result.hits
        ],
        embedding_model=result.embedding_model,
        top_k=result.top_k,
        min_similarity=result.min_similarity,
    )
