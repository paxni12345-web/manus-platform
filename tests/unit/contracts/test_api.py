"""Unit tests for REST/SSE API request/response DTOs and OpenAPI schema generation.

Target: packages/contracts/api.py.
Constraints: Validates OpenAPI schemas, Thai default locale, and auth/task DTOs.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, cast

import pytest
from pydantic import ValidationError
from pydantic.json_schema import models_json_schema

from packages.contracts.api import (
    AdminKillResponse,
    ApiKeySummary,
    AuthTokenResponse,
    BillingWebhookEvent,
    CancelTaskResponse,
    CreateApiKeyRequest,
    CreateApiKeyResponse,
    CreateTaskRequest,
    ErrorResponse,
    HealthResponse,
    OAuthCallbackRequest,
    OkResponse,
    Page,
    PostTaskMessageRequest,
    PresignedUploadResponse,
    PublicShareReplayResponse,
    ReadinessResponse,
    ReplayResponse,
    SearchProviderStatus,
    ShareTaskRequest,
    ShareTaskResponse,
    TaskDetailResponse,
    TaskFilesResponse,
    TaskResponse,
    TaskSummary,
    UpdateMeRequest,
    UploadCompleteRequest,
    UsageResponse,
    UserProfileResponse,
)
from packages.contracts.common import (
    new_api_key_id,
    new_approval_id,
    new_file_id,
    new_task_id,
    new_user_id,
    utc_now,
)
from packages.contracts.errors import ErrorCode
from packages.contracts.task import TaskBudget, TaskMode, TaskStatus


def test_all_api_models_generate_valid_openapi_json_schema() -> None:
    """Every API DTO must generate clean JSON schemas without TypeErrors or cycles."""
    api_models = [
        OkResponse,
        ErrorResponse,
        HealthResponse,
        SearchProviderStatus,
        ReadinessResponse,
        OAuthCallbackRequest,
        AuthTokenResponse,
        UserProfileResponse,
        UpdateMeRequest,
        CreateTaskRequest,
        TaskSummary,
        TaskResponse,
        TaskDetailResponse,
        PostTaskMessageRequest,
        CancelTaskResponse,
        ReplayResponse,
        TaskFilesResponse,
        PresignedUploadResponse,
        UploadCompleteRequest,
        UsageResponse,
        CreateApiKeyRequest,
        ApiKeySummary,
        CreateApiKeyResponse,
        ShareTaskRequest,
        ShareTaskResponse,
        PublicShareReplayResponse,
        AdminKillResponse,
        BillingWebhookEvent,
        Page[TaskSummary],
    ]
    _, top_schema = models_json_schema(
        cast(Any, [(m, "validation") for m in api_models])
    )
    defs = top_schema.get("$defs", {})
    assert "TaskResponse" in defs
    assert "ErrorResponse" in defs
    assert "ReplayResponse" in defs
    assert "searxng_url" not in str(defs)


def test_user_profile_locale_default_and_email_validation() -> None:
    """UserProfileResponse defaults to Thai locale ('th') and validates EmailStr."""
    profile = UserProfileResponse(
        id=new_user_id(),
        email="user@example.com",
        name="Somchai",
        created_at=utc_now(),
    )
    assert profile.locale == "th"

    with pytest.raises(ValidationError):
        UserProfileResponse(
            id=new_user_id(),
            email="not-an-email",
            name="Bad",
            created_at=utc_now(),
        )

    upd = UpdateMeRequest(locale="en")
    assert upd.locale == "en"
    with pytest.raises(ValidationError):
        UpdateMeRequest(locale="fr")  # type: ignore[arg-type]


def test_post_task_message_and_task_detail_dtos() -> None:
    """PostTaskMessageRequest requires text content or approval decision."""
    with pytest.raises(ValidationError):
        PostTaskMessageRequest()
    with pytest.raises(ValidationError):
        PostTaskMessageRequest(content="   ")

    msg_req = PostTaskMessageRequest(content="Use CSV format")
    assert msg_req.content == "Use CSV format"

    apr_req = PostTaskMessageRequest(approval_id=new_approval_id(), approved=True)
    assert apr_req.approved is True

    detail = TaskDetailResponse(
        id=new_task_id(),
        user_id=new_user_id(),
        title="Analyze",
        prompt="Analyze sales.csv",
        mode=TaskMode.fast,
        status=TaskStatus.running,
        budget=TaskBudget(),
        spent_usd=Decimal("0.05"),
        created_at=utc_now(),
    )
    assert TaskDetailResponse.model_validate_json(detail.model_dump_json()) == detail

    key_resp = CreateApiKeyResponse(
        api_key=ApiKeySummary(
            id=new_api_key_id(),
            name="ci-key",
            prefix="mp_live",
            scopes=["tasks:read"],
            created_at=utc_now(),
        ),
        secret="mp_live_example_once",
    )
    assert key_resp.api_key.prefix == "mp_live"
    assert ErrorResponse(code=ErrorCode.NOT_FOUND_TASK, message="Missing").code == (
        ErrorCode.NOT_FOUND_TASK
    )
    assert (
        PresignedUploadResponse(
            file_id=new_file_id(),
            upload_url="https://s3.example.com/put",
            storage_key="uploads/1",
            expires_at=utc_now(),
        ).storage_key
        == "uploads/1"
    )
