"""Unit tests for `packages/security/content_limits.py`.

Validates prompt character limits, per-task attachment count caps, single-file
byte limits, and explicit `ErrorCode.VALIDATION_ERROR` details on violations.
"""

from __future__ import annotations

import pytest

from packages.config.limits import (
    MAX_ATTACHMENTS_PER_TASK,
    MAX_PROMPT_CHARS,
    MAX_UPLOAD_FILE_BYTES,
    LimitsConfig,
)
from packages.contracts.errors import AppError, ErrorCode
from packages.security.content_limits import (
    ContentLimitValidator,
    validate_attachment_count,
    validate_file_size,
    validate_prompt_size,
)

pytestmark = [pytest.mark.unit, pytest.mark.security]


def test_default_limits_allow_boundary_and_reject_excess() -> None:
    """Boundary values pass while +1 over any limit emits clear error details."""
    assert validate_prompt_size("x" * MAX_PROMPT_CHARS) == "x" * MAX_PROMPT_CHARS
    with pytest.raises(AppError) as exc_info:
        validate_prompt_size("x" * (MAX_PROMPT_CHARS + 1))
    assert exc_info.value.code == ErrorCode.VALIDATION_ERROR
    assert exc_info.value.details["field"] == "prompt"
    assert exc_info.value.details["max_chars"] == MAX_PROMPT_CHARS

    with pytest.raises(AppError):
        validate_prompt_size("   ", allow_empty=False)
    assert validate_prompt_size("", allow_empty=True) == ""

    assert (
        validate_attachment_count(MAX_ATTACHMENTS_PER_TASK) == MAX_ATTACHMENTS_PER_TASK
    )
    with pytest.raises(AppError) as exc_info:
        validate_attachment_count(MAX_ATTACHMENTS_PER_TASK + 1)
    assert exc_info.value.code == ErrorCode.VALIDATION_ERROR
    assert exc_info.value.details["field"] == "attachments"

    assert validate_file_size(MAX_UPLOAD_FILE_BYTES) == MAX_UPLOAD_FILE_BYTES
    with pytest.raises(AppError) as exc_info:
        validate_file_size(MAX_UPLOAD_FILE_BYTES + 1, filename="huge.pdf")
    assert exc_info.value.code == ErrorCode.VALIDATION_ERROR
    assert "huge.pdf" in exc_info.value.message


def test_content_limit_validator_rejects_negative_and_oversized_inputs() -> None:
    """Composite validator rejects negative counts/sizes and enforces caps."""
    validator = ContentLimitValidator(
        LimitsConfig(
            max_prompt_chars=50,
            max_attachments_per_task=2,
            max_upload_file_bytes=1024,
        )
    )
    validator.validate_task_inputs(
        prompt="Analyze report.csv", attachment_sizes=[100, 1024]
    )

    with pytest.raises(AppError):
        validator.validate_task_inputs(prompt="a" * 51, attachment_sizes=[10])
    with pytest.raises(AppError):
        validator.validate_task_inputs(prompt="ok", attachment_sizes=[10, 20, 30])
    with pytest.raises(AppError):
        validator.validate_task_inputs(prompt="ok", attachment_sizes=[1025])
    with pytest.raises(AppError):
        validate_attachment_count(-1)
    with pytest.raises(AppError):
        validate_file_size(-5)
