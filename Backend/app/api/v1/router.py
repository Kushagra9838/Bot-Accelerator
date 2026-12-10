from fastapi import APIRouter

from app.api.v1.routes import (
    admin_auth,
    api_keys,
    bots,
    chat,
    documents,
    jobs,
    knowledge_profiles,
    provider_keys,
    search,
    stats,
    tenants,
    tools,
    widget,
)

api_router = APIRouter()
api_router.include_router(admin_auth.router)
api_router.include_router(tenants.router)
api_router.include_router(stats.router)
api_router.include_router(bots.router)
api_router.include_router(provider_keys.router)
api_router.include_router(documents.router)
api_router.include_router(search.router)
api_router.include_router(knowledge_profiles.router)
api_router.include_router(api_keys.router)
api_router.include_router(tools.router)
api_router.include_router(chat.router)
api_router.include_router(widget.router)
api_router.include_router(jobs.router)
