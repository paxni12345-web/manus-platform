"""Unit tests for agent_sdk.models alignment with platform contracts."""

from __future__ import annotations

from decimal import Decimal

import pytest
from agent_sdk.models import (
    ApiKey,
    CreateApiKeyResult,
    FileRef,
    OkResponse,
    PresignedUpload,
    Schedule,
    SignedUrl,
    Task,
    TaskDetail,
    TaskEvent,
    TaskPage,
)


def test_sdk_models_validate_contract_payloads_and_extra_fields() -> None:
    task = Task.model_validate(
        {
            "id": "t-1",
            "title": "Analyze",
            "prompt": "do it",
            "mode": "fast",
            "status": "running",
            "spent_usd": "1.25",
            "future_field": "kept",
        }
    )
    assert task.spent_usd == Decimal("1.25")
    assert task.get("id") == "t-1"
    assert task["future_field"] == "kept"
    with pytest.raises(KeyError):
        _ = task["nonexistent"]

    detail = TaskDetail.model_validate(
        {
            "id": "t-1",
            "status": "completed",
            "messages": [{"id": "m1", "role": "assistant", "content": "done"}],
            "files": [{"id": "f1", "filename": "out.csv", "size_bytes": 42}],
        }
    )
    assert detail.messages[0].content == "done"
    assert detail.files[0].filename == "out.csv"

    page = TaskPage.model_validate(
        {"items": [{"id": "t-1"}], "next_cursor": "c2", "has_more": True}
    )
    assert page.has_more is True
    assert page.next_cursor == "c2"

    assert OkResponse().ok is True
    assert SignedUrl.model_validate({"url": "https://s3/get"}).url == "https://s3/get"
    assert PresignedUpload.model_validate({"file_id": "f1"}).file_id == "f1"
    assert FileRef.model_validate({"id": "f1"}).mime == "application/octet-stream"
    assert (
        Schedule.model_validate(
            {"id": "s1", "name": "n", "cron_expr": "* * * * *"}
        ).timezone
        == "Asia/Bangkok"
    )
    assert ApiKey.model_validate({"id": "k1", "name": "ci"}).scopes == []
    assert CreateApiKeyResult.model_validate({"id": "k1", "key": "sk"}).key == "sk"
    assert TaskEvent.model_validate({"id": "1", "event": "done"}).event == "done"
