"""REST API and SSE endpoint request/response DTOs and ErrorResponse envelope.

Callers: FastAPI routers/middleware, api-client TypeScript codegen, and API unit tests.
Constraints: Generates clean OpenAPI JSON Schema; locale defaults to 'th' ('th'|'en').
"""

from __future__ import annotations

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, model_validator

from packages.contracts.common import (
    ApiKeyId,
    ApprovalId,
    FileId,
    JsonDict,
    Money,
    Page,
    PageParams,
    TaskId,
    UserId,
    UtcDateTime,
)
from packages.contracts.errors import ErrorCode
from packages.contracts.events.union import AnyEvent
from packages.contracts.files import FileRef, SignedUrl, UploadRequest
from packages.contracts.message import Message
from packages.contracts.task import CreateTaskRequest, Task, TaskMode, TaskStatus
from packages.contracts.usage import CostBreakdown, QuotaState

Locale = Literal["th", "en"]
OAuthProvider = Literal["google", "github"]


class OkResponse(BaseModel):
    """Generic acknowledgement payload for idempotent mutations."""

    ok: bool = True


class ErrorResponse(BaseModel):
    """Standardized API error envelope returned by error_handler middleware."""

    code: ErrorCode
    message: str = Field(min_length=1)
    retryable: bool = False
    hint: str | None = None
    request_id: str | None = None
    details: JsonDict = Field(default_factory=dict)


class HealthResponse(BaseModel):
    """Liveness probe response returned by GET /healthz."""

    status: Literal["ok"] = "ok"
    version: str = Field(min_length=1)


class SearchProviderStatus(BaseModel):
    """Public search mode readiness without exposing admin-only SEARXNG_URL."""

    primary: str
    mode: str
    fallback_available: bool


class ReadinessResponse(BaseModel):
    """Dependency readiness summary returned by GET /readyz."""

    status: Literal["ready", "degraded", "unavailable"]
    checks: dict[str, bool]
    search: SearchProviderStatus | None = None


class OAuthCallbackRequest(BaseModel):
    """OAuth PKCE callback exchange payload for Google or GitHub."""

    code: str = Field(min_length=1)
    state: str = Field(min_length=1)
    code_verifier: str = Field(min_length=1)


class AuthTokenResponse(BaseModel):
    """Short-lived access token payload issued alongside httpOnly refresh cookies."""

    access_token: str = Field(min_length=1)
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(gt=0)


class UserProfileResponse(BaseModel):
    """Authenticated user profile and localization preferences."""

    id: UserId
    email: EmailStr
    name: str = Field(min_length=1)
    locale: Locale = "th"
    plan: str = "free"
    default_org_id: str | None = None
    created_at: UtcDateTime


class UpdateMeRequest(BaseModel):
    """Partial update payload for user profile name or UI locale."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    locale: Locale | None = None
    default_org_id: str | None = None


class TaskSummary(BaseModel):
    """Compact task representation used in paginated task history listings."""

    id: TaskId
    title: str
    mode: TaskMode
    status: TaskStatus
    spent_usd: Money = Decimal(0)
    org_id: str | None = None
    created_at: UtcDateTime
    finished_at: UtcDateTime | None = None


class TaskResponse(Task):
    """Full task DTO returned by POST /v1/tasks and task mutations."""


class TaskDetailResponse(TaskResponse):
    """Expanded task view including conversation messages and deliverable files."""

    messages: list[Message] = Field(default_factory=list)
    deliverables: list[FileRef] = Field(default_factory=list)


class PostTaskMessageRequest(BaseModel):
    """User message, ask_user reply, or approval resolution submitted to a task."""

    content: str | None = Field(default=None, min_length=1, max_length=50_000)
    attachments: list[FileId] = Field(default_factory=list)
    approval_id: ApprovalId | None = None
    approved: bool | None = None

    @model_validator(mode="after")
    def _validate_message_or_approval(self) -> PostTaskMessageRequest:
        has_content = self.content is not None and bool(self.content.strip())
        has_approval = self.approval_id is not None and self.approved is not None
        if not has_content and not has_approval:
            raise ValueError(
                "PostTaskMessageRequest requires content or (approval_id, approved)"
            )
        return self


class CancelTaskResponse(BaseModel):
    """Response confirming task cancellation request."""

    task_id: TaskId
    status: TaskStatus


class ReplayResponse(BaseModel):
    """Timeline events and file index for replaying a completed or active task."""

    task: TaskSummary
    events: list[AnyEvent] = Field(default_factory=list)
    files: list[FileRef] = Field(default_factory=list)


class TaskFilesResponse(BaseModel):
    """Listing of files generated or attached within a task workspace."""

    items: list[FileRef] = Field(default_factory=list)


class PresignedUploadResponse(BaseModel):
    """Presigned upload URL and metadata returned by POST /v1/uploads."""

    file_id: FileId
    upload_url: str = Field(min_length=1)
    storage_key: str = Field(min_length=1)
    expires_at: UtcDateTime


class UploadCompleteRequest(BaseModel):
    """Client confirmation after uploading bytes to presigned object storage."""

    sha256: str | None = None


class UsageResponse(BaseModel):
    """Quota status and USD cost breakdown returned by GET /v1/usage."""

    quota: QuotaState
    breakdown: CostBreakdown


class CreateApiKeyRequest(BaseModel):
    """Request to mint a new scoped API key."""

    name: str = Field(min_length=1, max_length=100)
    scopes: list[str] = Field(default_factory=lambda: ["tasks:read", "tasks:write"])


class ApiKeySummary(BaseModel):
    """Public metadata for an API key (secret value omitted)."""

    id: ApiKeyId
    name: str
    prefix: str
    scopes: list[str]
    created_at: UtcDateTime
    last_used_at: UtcDateTime | None = None
    revoked_at: UtcDateTime | None = None


class CreateApiKeyResponse(BaseModel):
    """Response returning the newly created API key and one-time plaintext secret."""

    api_key: ApiKeySummary
    secret: str = Field(min_length=1)


class ShareTaskRequest(BaseModel):
    """Request to create a read-only public replay share link."""

    expires_in_seconds: int | None = Field(default=None, gt=0)


class ShareTaskResponse(BaseModel):
    """Public share token and URL returned by POST /v1/tasks/{id}/share."""

    token: str = Field(min_length=1)
    share_url: str = Field(min_length=1)
    expires_at: UtcDateTime | None = None


class PublicShareReplayResponse(BaseModel):
    """Read-only public replay payload returned by GET /v1/share/{token}."""

    task: TaskSummary
    events: list[AnyEvent] = Field(default_factory=list)
    deliverables: list[FileRef] = Field(default_factory=list)


class AdminKillResponse(BaseModel):
    """Admin operational kill-switch response for POST /v1/admin/tasks/{id}/kill."""

    task_id: TaskId
    status: TaskStatus
    killed: bool = True


class BillingWebhookEvent(BaseModel):
    """Signed billing provider webhook payload for subscription plan updates."""

    event_id: str = Field(min_length=1)
    user_id: UserId
    plan_id: str = Field(min_length=1)
    status: Literal["active", "past_due", "cancelled"]


__all__ = ["AdminKillResponse", "ApiKeySummary", "AuthTokenResponse"]
__all__ += ["BillingWebhookEvent", "CancelTaskResponse", "CreateApiKeyRequest"]
__all__ += ["CreateApiKeyResponse", "CreateTaskRequest", "ErrorResponse"]
__all__ += ["HealthResponse", "Locale", "OAuthCallbackRequest", "OAuthProvider"]
__all__ += ["OkResponse", "Page", "PageParams", "PostTaskMessageRequest"]
__all__ += ["PresignedUploadResponse", "PublicShareReplayResponse"]
__all__ += ["ReadinessResponse", "ReplayResponse", "SearchProviderStatus"]
__all__ += ["ShareTaskRequest", "ShareTaskResponse", "SignedUrl"]
__all__ += ["TaskDetailResponse", "TaskFilesResponse", "TaskResponse"]
__all__ += ["TaskSummary", "UpdateMeRequest", "UploadCompleteRequest"]
__all__ += ["UploadRequest", "UsageResponse", "UserProfileResponse"]
