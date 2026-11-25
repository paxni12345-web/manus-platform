"""Extended LINE Official Account capabilities (Flex, Quick Reply, Rich Menu, LIFF)."""

from __future__ import annotations

from packages.channels.line_ext.broadcast_planner import (
    BroadcastPlan,
    QuotaStatus,
    plan_broadcast,
)
from packages.channels.line_ext.flex_builder import (
    FlexValidationResult,
    build_flex_bubble,
    build_flex_carousel,
    build_flex_message,
    validate_flex_payload,
)
from packages.channels.line_ext.flex_templates import (
    render_approval_flex,
    render_invoice_flex,
    render_search_results_flex,
    render_status_flex,
    render_task_summary_flex,
)
from packages.channels.line_ext.group_room_handler import (
    GroupPolicyDecision,
    evaluate_group_message,
)
from packages.channels.line_ext.liff_bridge import (
    LiffIdTokenClaims,
    build_liff_url,
    verify_liff_id_token,
)
from packages.channels.line_ext.media_handler import (
    LineMediaAttachment,
    prepare_media_download,
    validate_outbound_media,
)
from packages.channels.line_ext.profile_cache import LineProfile, ProfileCache
from packages.channels.line_ext.quick_reply_builder import (
    ApprovalTokenStore,
    build_approval_quick_reply,
)
from packages.channels.line_ext.rich_menu import RichMenuArea, RichMenuManager
from packages.channels.line_ext.webhook_retry_policy import (
    WebhookDeduplicator,
    WebhookDispatchPlan,
)

__all__ = [
    "ApprovalTokenStore",
    "BroadcastPlan",
    "FlexValidationResult",
    "GroupPolicyDecision",
    "LiffIdTokenClaims",
    "LineMediaAttachment",
    "LineProfile",
    "ProfileCache",
    "QuotaStatus",
    "RichMenuArea",
    "RichMenuManager",
    "WebhookDeduplicator",
    "WebhookDispatchPlan",
    "build_approval_quick_reply",
    "build_flex_bubble",
    "build_flex_carousel",
    "build_flex_message",
    "build_liff_url",
    "evaluate_group_message",
    "plan_broadcast",
    "prepare_media_download",
    "render_approval_flex",
    "render_invoice_flex",
    "render_search_results_flex",
    "render_status_flex",
    "render_task_summary_flex",
    "validate_flex_payload",
    "validate_outbound_media",
    "verify_liff_id_token",
]
