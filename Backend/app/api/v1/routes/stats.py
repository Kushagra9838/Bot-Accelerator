from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import DbSession, get_current_admin
from app.schemas.stats import PlatformStats
from app.services import stats as stats_service

router = APIRouter(prefix="/admin/stats", tags=["admin-stats"], dependencies=[Depends(get_current_admin)])


@router.get("", response_model=PlatformStats)
async def get_stats(db: DbSession, days: Annotated[int, Query(ge=1, le=90)] = 14):
    """Platform-wide totals and recent visitor activity for the admin dashboard."""
    return await stats_service.platform_stats(db, days=days)
