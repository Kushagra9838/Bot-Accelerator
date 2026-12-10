from fastapi import APIRouter

from app.api.deps import Audited
from app.api.v1.routes import (
    admin_auth,
    api_keys,
    auth,
    bots,
    chat,
    documents,
    invites,
    jobs,
    knowledge_profiles,
    provider_keys,
    search,
    stats,
    team,
    tenants,
    tools,
    widget,
)

api_router = APIRouter()
api_router.include_router(admin_auth.router)
api_router.include_router(auth.router)
api_router.include_router(invites.router)
api_router.include_router(team.router, dependencies=[Audited])
api_router.include_router(tenants.router, dependencies=[Audited])
api_router.include_router(stats.router)
api_router.include_router(bots.router, dependencies=[Audited])
api_router.include_router(provider_keys.router, dependencies=[Audited])
api_router.include_router(documents.router, dependencies=[Audited])
api_router.include_router(search.router, dependencies=[Audited])
api_router.include_router(knowledge_profiles.router)
api_router.include_router(api_keys.router, dependencies=[Audited])
api_router.include_router(tools.router, dependencies=[Audited])
api_router.include_router(chat.router)
api_router.include_router(widget.router)
api_router.include_router(jobs.router)
