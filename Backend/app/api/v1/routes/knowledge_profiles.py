from fastapi import APIRouter, Depends

from app.api.deps import get_current_admin
from app.services.knowledge_profiles import PROFILES

router = APIRouter(
    prefix="/admin/knowledge-profiles", tags=["admin-knowledge"], dependencies=[Depends(get_current_admin)]
)


@router.get("")
async def list_profiles() -> list[dict]:
    """Presets for a bot's knowledge settings. The admin UI applies them to the bot's RAG config."""
    return PROFILES
