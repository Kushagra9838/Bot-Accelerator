from fastapi import APIRouter, Request
from sqlalchemy import text

from app.db.session import engine

router = APIRouter(tags=["health"])


@router.get("/health")
async def health(request: Request):
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    await request.app.state.arq.ping()
    return {"status": "ok", "db": "ok", "redis": "ok"}
