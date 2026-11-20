"""Content and attachment limit validators backed by `packages.config.limits`.

Enforces prompt length, per-task attachment count, and single-file byte limits
with explicit `AppError(ErrorCode.VALIDATION_ERROR)` diagnostics.
"""

from __future__ import annotations

from collections.abc import Sequence

from packages.config.limits import (
    MAX_ATTACHMENTS_PER_TASK,
    MAX_PROMPT_CHARS,
    MAX_UPLOAD_FILE_BYTES,
    LimitsConfig,
)
from packages.contracts.errors import AppError, ErrorCode


def validate_prompt_size(
    prompt: str,
    *,
    max_chars: int = MAX_PROMPT_CHARS,
    allow_empty: bool = False,
) -> str:
    """Validate that `prompt` does not exceed `max_chars` (or empty when disallowed)."""
    if not allow_empty and not prompt.strip():
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "Prompt must not be empty.",
            details={"field": "prompt"},
        )
    if len(prompt) > max_chars:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            f"Prompt exceeds maximum length of {max_chars} characters.",
            details={
                "field": "prompt",
                "actual_chars": len(prompt),
                "max_chars": max_chars,
            },
            hint=f"Shorten the prompt to at most {max_chars} characters.",
        )
    return prompt


def validate_attachment_count(
    count: int,
    *,
    max_attachments: int = MAX_ATTACHMENTS_PER_TASK,
) -> int:
    """Validate that attachment count per task is within `[0, max_attachments]`."""
    if count < 0:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "Attachment count cannot be negative.",
            details={"field": "attachments", "actual_count": count},
        )
    if count > max_attachments:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            f"Too many attachments ({count}); maximum per task is {max_attachments}.",
            details={
                "field": "attachments",
                "actual_count": count,
                "max_attachments": max_attachments,
            },
            hint=f"Attach at most {max_attachments} files per task.",
        )
    return count


def validate_file_size(
    size_bytes: int,
    *,
    max_bytes: int = MAX_UPLOAD_FILE_BYTES,
    filename: str | None = None,
) -> int:
    """Validate that a single file payload does not exceed `max_bytes`."""
    if size_bytes < 0:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "File size cannot be negative.",
            details={"field": "file_size", "actual_bytes": size_bytes},
        )
    if size_bytes > max_bytes:
        label = f"File '{filename}'" if filename else "File"
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            f"{label} exceeds maximum size of {max_bytes} bytes.",
            details={
                "field": "file_size",
                "filename": filename,
                "actual_bytes": size_bytes,
                "max_bytes": max_bytes,
            },
            hint=f"Upload files smaller than or equal to {max_bytes} bytes.",
        )
    return size_bytes


class ContentLimitValidator:
    """Validator applying task prompt, attachment count, and file size caps."""

    def __init__(self, limits: LimitsConfig | None = None) -> None:
        self.limits = limits or LimitsConfig()

    def check_prompt(self, prompt: str, *, allow_empty: bool = False) -> str:
        """Validate prompt length against configured `max_prompt_chars`."""
        return validate_prompt_size(
            prompt,
            max_chars=self.limits.max_prompt_chars,
            allow_empty=allow_empty,
        )

    def check_attachment_count(self, count: int) -> int:
        """Validate attachment count against configured `max_attachments_per_task`."""
        return validate_attachment_count(
            count,
            max_attachments=self.limits.max_attachments_per_task,
        )

    def check_file_size(self, size_bytes: int, *, filename: str | None = None) -> int:
        """Validate individual file size against `max_upload_file_bytes`."""
        return validate_file_size(
            size_bytes,
            max_bytes=self.limits.max_upload_file_bytes,
            filename=filename,
        )

    def validate_task_inputs(
        self,
        *,
        prompt: str,
        attachment_sizes: Sequence[int] = (),
        allow_empty_prompt: bool = False,
    ) -> None:
        """Validate task prompt plus all attached file counts and sizes together."""
        self.check_prompt(prompt, allow_empty=allow_empty_prompt)
        self.check_attachment_count(len(attachment_sizes))
        for idx, size in enumerate(attachment_sizes):
            self.check_file_size(size, filename=f"attachment[{idx}]")
