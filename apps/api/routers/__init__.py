"""Central router registry aggregating all REST, SSE, and health API routers.

Collects every FastAPI ``APIRouter`` across auth, tasks, execution streams,
files, uploads, sharing, usage, billing webhooks, admin, and health probes.
"""

from __future__ import annotations

from fastapi import APIRouter, FastAPI

from apps.api.routers.admin import router as admin_router
from apps.api.routers.api_keys import router as api_keys_router
from apps.api.routers.auth import router as auth_router
from apps.api.routers.connectors import router as connectors_router
from apps.api.routers.events import router as events_router
from apps.api.routers.feedback import router as feedback_router
from apps.api.routers.files import router as files_router
from apps.api.routers.health import router as health_router
from apps.api.routers.invitations import router as invitations_router
from apps.api.routers.knowledge import router as knowledge_router
from apps.api.routers.mcp import router as mcp_router
from apps.api.routers.members import router as members_router
from apps.api.routers.memory import router as memory_router
from apps.api.routers.messages import router as messages_router
from apps.api.routers.notifications import router as notifications_router
from apps.api.routers.orgs import router as orgs_router
from apps.api.routers.policies import router as policies_router
from apps.api.routers.privacy import router as privacy_router
from apps.api.routers.replay import router as replay_router
from apps.api.routers.schedules import router as schedules_router
from apps.api.routers.share import router as share_router
from apps.api.routers.skills import router as skills_router
from apps.api.routers.status import router as status_router
from apps.api.routers.takeover import router as takeover_router
from apps.api.routers.tasks import router as tasks_router
from apps.api.routers.templates import router as templates_router
from apps.api.routers.triggers import router as triggers_router
from apps.api.routers.uploads import router as uploads_router
from apps.api.routers.usage import router as usage_router
from apps.api.routers.users import router as users_router
from apps.api.routers.webhook_endpoints import router as webhook_endpoints_router
from apps.api.routers.webhooks import router as webhooks_router
from apps.api.routers.workspaces import router as workspaces_router

all_routers: tuple[APIRouter, ...] = (
    health_router,
    auth_router,
    users_router,
    api_keys_router,
    usage_router,
    tasks_router,
    messages_router,
    events_router,
    replay_router,
    files_router,
    uploads_router,
    share_router,
    admin_router,
    webhooks_router,
    connectors_router,
    mcp_router,
    skills_router,
    memory_router,
    knowledge_router,
    schedules_router,
    triggers_router,
    templates_router,
    feedback_router,
    takeover_router,
    orgs_router,
    members_router,
    invitations_router,
    policies_router,
    workspaces_router,
    notifications_router,
    webhook_endpoints_router,
    status_router,
    privacy_router,
)


def register_routers(app: FastAPI) -> None:
    """Attach every platform API router onto ``app``."""
    for router in all_routers:
        app.include_router(router)


__all__ = [
    "admin_router",
    "all_routers",
    "api_keys_router",
    "auth_router",
    "events_router",
    "files_router",
    "health_router",
    "messages_router",
    "register_routers",
    "replay_router",
    "share_router",
    "tasks_router",
    "uploads_router",
    "usage_router",
    "users_router",
    "webhooks_router",
]
