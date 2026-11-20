"""Workspace file reference, upload request, and signed download URL contracts.

Callers: Messages, tools, events, API file/upload endpoints, and finish validation.
Constraints: FileRef.path must be relative under /workspace (no '..' or leading '/').
"""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from packages.contracts.common import FileId, TaskId, UtcDateTime


def validate_workspace_relative_path(path: str) -> str:
    """Ensure path is a safe relative POSIX path strictly inside /workspace."""
    if not path or not path.strip():
        raise ValueError("Workspace file path must be non-empty")
    if "\x00" in path:
        raise ValueError("Workspace file path must not contain null bytes")
    if "\\" in path:
        raise ValueError("Workspace file path must use POSIX '/' separators")
    if path.startswith("/"):
        raise ValueError("Workspace file path must be relative, not start with '/'")
    if len(path) >= 2 and path[1] == ":" and path[0].isalpha():
        raise ValueError("Workspace file path must not contain a Windows drive prefix")

    parts = path.split("/")
    for part in parts:
        if part == "" or part == "." or part == "..":
            raise ValueError(f"Invalid relative workspace path segment in {path!r}")
    return path


class FileRef(BaseModel):
    """Metadata reference for a file produced or uploaded within a task workspace."""

    id: FileId
    task_id: TaskId
    path: str
    mime: str = Field(min_length=1)
    size: int = Field(ge=0)
    storage_key: str = Field(min_length=1)
    is_deliverable: bool = False
    sha256: str | None = None
    created_at: UtcDateTime | None = None

    @field_validator("path")
    @classmethod
    def _validate_path(cls, value: str) -> str:
        return validate_workspace_relative_path(value)


class UploadRequest(BaseModel):
    """Client request to obtain a presigned upload URL for a workspace input file."""

    filename: str = Field(min_length=1, max_length=255)
    mime: str = Field(min_length=1)
    size: int = Field(gt=0)
    sha256: str | None = None

    @field_validator("filename")
    @classmethod
    def _validate_filename(cls, value: str) -> str:
        if "\x00" in value or "/" in value or "\\" in value:
            raise ValueError("Upload filename must not contain path separators")
        if value in {".", ".."} or not value.strip():
            raise ValueError("Invalid upload filename")
        return value


class SignedUrl(BaseModel):
    """Time-limited presigned URL for reading or uploading an object."""

    url: str = Field(min_length=1)
    expires_at: UtcDateTime

    @field_validator("url")
    @classmethod
    def _validate_url(cls, value: str) -> str:
        if not value.startswith(("https://", "http://", "/")):
            raise ValueError(
                "SignedUrl.url must be an http(s) URL or root-relative path"
            )
        return value


__all__ = ["FileRef", "SignedUrl", "UploadRequest", "validate_workspace_relative_path"]
