"""Central router registry aggregating all REST, SSE, and health API routers.

Collects every FastAPI ``APIRouter`` across auth, tasks, execution streams,
files, uploads, sharing, usage, billing webhooks, admin, and health probes.
"""

from __future__ import annotations

from fastapi import APIRouter, FastAPI

from apps.api.routers.admin import router as admin_router
from apps.api.routers.admin_costs import router as admin_costs_router
from apps.api.routers.admin_flags import router as admin_flags_router
from apps.api.routers.admin_mlops import router as admin_mlops_router
from apps.api.routers.admin_moderation import router as admin_moderation_router
from apps.api.routers.admin_orgs import router as admin_orgs_router
from apps.api.routers.admin_sandboxes import router as admin_sandboxes_router
from apps.api.routers.admin_support import router as admin_support_router
from apps.api.routers.admin_system import router as admin_system_router
from apps.api.routers.admin_tasks import router as admin_tasks_router
from apps.api.routers.admin_users import router as admin_users_router
from apps.api.routers.api_keys import router as api_keys_router
from apps.api.routers.audit import router as audit_router
from apps.api.routers.auth import router as auth_router
from apps.api.routers.billing import router as billing_router
from apps.api.routers.branches import router as branches_router
from apps.api.routers.channel_webhooks import router as channel_webhooks_router
from apps.api.routers.channels import router as channels_router
from apps.api.routers.compliance import router as compliance_router
from apps.api.routers.connectors import router as connectors_router
from apps.api.routers.cost_estimates import router as cost_estimates_router
from apps.api.routers.creator import router as creator_router
from apps.api.routers.credits import router as credits_router
from apps.api.routers.dlp import router as dlp_router
from apps.api.routers.events import router as events_router
from apps.api.routers.feedback import router as feedback_router
from apps.api.routers.files import router as files_router
from apps.api.routers.gui_sessions import router as gui_sessions_router
from apps.api.routers.health import router as health_router
from apps.api.routers.invitations import router as invitations_router
from apps.api.routers.knowledge import router as knowledge_router
from apps.api.routers.learning import router as learning_router
from apps.api.routers.legal_holds import router as legal_holds_router
from apps.api.routers.marketplace import router as marketplace_router
from apps.api.routers.mcp import router as mcp_router
from apps.api.routers.members import router as members_router
from apps.api.routers.memory import router as memory_router
from apps.api.routers.messages import router as messages_router
from apps.api.routers.notifications import router as notifications_router
from apps.api.routers.org_keys import router as org_keys_router
from apps.api.routers.orgs import router as orgs_router
from apps.api.routers.partners import router as partners_router
from apps.api.routers.policies import router as policies_router
from apps.api.routers.policy_docs import router as policy_docs_router
from apps.api.routers.previews import router as previews_router
from apps.api.routers.privacy import router as privacy_router
from apps.api.routers.quotes import router as quotes_router
from apps.api.routers.render_jobs import router as render_jobs_router
from apps.api.routers.replay import router as replay_router
from apps.api.routers.schedules import router as schedules_router
from apps.api.routers.scim import router as scim_router
from apps.api.routers.session_policies import router as session_policies_router
from apps.api.routers.share import router as share_router
from apps.api.routers.siem import router as siem_router
from apps.api.routers.skills import router as skills_router
from apps.api.routers.sso import router as sso_router
from apps.api.routers.status import router as status_router
from apps.api.routers.takeover import router as takeover_router
from apps.api.routers.tasks import router as tasks_router
from apps.api.routers.team import router as team_router
from apps.api.routers.telephony import router as telephony_router
from apps.api.routers.templates import router as templates_router
from apps.api.routers.triggers import router as triggers_router
from apps.api.routers.uploads import router as uploads_router
from apps.api.routers.usage import router as usage_router
from apps.api.routers.users import router as users_router
from apps.api.routers.verification import router as verification_router
from apps.api.routers.voice import router as voice_router
from apps.api.routers.webhook_endpoints import router as webhook_endpoints_router
from apps.api.routers.webhooks import router as webhooks_router
from apps.api.routers.workspaces import router as workspaces_router

all_routers: tuple[APIRouter, ...] = (
    health_router,
    auth_router,
    users_router,
    api_keys_router,
    usage_router,
    billing_router,
    credits_router,
    tasks_router,
    messages_router,
    events_router,
    replay_router,
    files_router,
    uploads_router,
    share_router,
    admin_router,
    admin_costs_router,
    admin_flags_router,
    admin_moderation_router,
    admin_orgs_router,
    admin_sandboxes_router,
    admin_system_router,
    admin_tasks_router,
    admin_users_router,
    admin_support_router,
    admin_mlops_router,
    webhooks_router,
    connectors_router,
    channels_router,
    channel_webhooks_router,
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
    policy_docs_router,
    session_policies_router,
    workspaces_router,
    notifications_router,
    webhook_endpoints_router,
    status_router,
    privacy_router,
    audit_router,
    sso_router,
    scim_router,
    dlp_router,
    compliance_router,
    legal_holds_router,
    org_keys_router,
    siem_router,
    team_router,
    branches_router,
    cost_estimates_router,
    creator_router,
    gui_sessions_router,
    learning_router,
    marketplace_router,
    partners_router,
    previews_router,
    quotes_router,
    render_jobs_router,
    telephony_router,
    verification_router,
    voice_router,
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
