"""Official Python SDK for the Manus / Iris autonomous agent platform."""

from __future__ import annotations

from agent_sdk.async_client import AsyncClient
from agent_sdk.client import Client
from agent_sdk.errors import (
    AgentSDKError,
    AuthenticationError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    QuotaExceededError,
    RateLimitedError,
    ServerError,
    ValidationError,
    error_from_response,
)
from agent_sdk.models import (
    ApiKey,
    CreateApiKeyResult,
    FileRef,
    Message,
    OkResponse,
    PresignedUpload,
    Schedule,
    SignedUrl,
    Task,
    TaskDetail,
    TaskEvent,
    TaskPage,
    TaskSummary,
)
from agent_sdk.webhooks import compute_webhook_signature, verify_webhook_signature

__all__ = [
    "AgentSDKError",
    "ApiKey",
    "AsyncClient",
    "AuthenticationError",
    "Client",
    "ConflictError",
    "CreateApiKeyResult",
    "FileRef",
    "ForbiddenError",
    "Message",
    "NotFoundError",
    "OkResponse",
    "PresignedUpload",
    "QuotaExceededError",
    "RateLimitedError",
    "Schedule",
    "ServerError",
    "SignedUrl",
    "Task",
    "TaskDetail",
    "TaskEvent",
    "TaskPage",
    "TaskSummary",
    "ValidationError",
    "compute_webhook_signature",
    "error_from_response",
    "verify_webhook_signature",
]
