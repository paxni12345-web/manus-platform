"""Unit tests for plan ingestion limits."""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.memory.ingestion.limits import enforce_ingestion_limits


def test_enforce_ingestion_limits_rejects_over_quota() -> None:
    enforce_ingestion_limits(
        plan_id="free", current_doc_count=0, file_bytes=1024, page_count=5
    )

    with pytest.raises(AppError) as exc_docs:
        enforce_ingestion_limits(plan_id="free", current_doc_count=25, file_bytes=100)
    assert exc_docs.value.code == ErrorCode.MEMORY_LIMIT_EXCEEDED

    with pytest.raises(AppError) as exc_pages:
        enforce_ingestion_limits(
            plan_id="free", current_doc_count=0, file_bytes=100, page_count=51
        )
    assert exc_pages.value.code == ErrorCode.MEMORY_LIMIT_EXCEEDED
