"""Pydantic request and response schemas for all sandbox tool-server HTTP endpoints.

Callers: Toolserver routers (shell, files, browser, python, ports) and sandbox client.
Constraints: Mirrors packages/contracts/sandbox.py; enforces strict payload bounds.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from packages.contracts.sandbox import ExecRequest, ExecResult, ResourceLimits


class PtyOpenRequest(BaseModel):
    """Request to open an interactive PTY shell session inside /workspace."""

    cwd: str = "/workspace"
    cols: int = Field(default=120, ge=20, le=500)
    rows: int = Field(default=32, ge=10, le=200)
    shell: str = Field(default="/bin/bash", min_length=1)


class PtySessionResponse(BaseModel):
    """PTY session state and buffered terminal output chunk."""

    session_id: str = Field(min_length=1)
    alive: bool
    output: str = ""
    cursor: int = Field(default=0, ge=0)
    exit_code: int | None = None


class PtyWriteRequest(BaseModel):
    """Input bytes/text written to an active PTY session stdin."""

    data: str


class PtyReadRequest(BaseModel):
    """Incremental read cursor request for an active PTY session."""

    cursor: int = Field(default=0, ge=0)
    max_bytes: int = Field(default=65_536, ge=1, le=1_048_576)


class BackgroundJobStatus(BaseModel):
    """Status snapshot for a supervised background process."""

    job_id: str
    pid: int
    command: str
    running: bool
    exit_code: int | None = None
    output_tail: str = ""


class FileReadRequest(BaseModel):
    """Bounded line-range file read request confined to /workspace."""

    path: str = Field(min_length=1)
    start_line: int = Field(default=1, ge=1)
    end_line: int | None = Field(default=None, ge=1)


class FileReadResponse(BaseModel):
    """File read response with content, line bounds, and truncation flag."""

    path: str
    content: str
    total_lines: int = Field(ge=0)
    truncated: bool = False


class FileWriteRequest(BaseModel):
    """Atomic workspace file creation or overwrite request."""

    path: str = Field(min_length=1)
    content: str
    create_dirs: bool = True


class FileEditRequest(BaseModel):
    """Targeted string replacement request inside an existing workspace file."""

    path: str = Field(min_length=1)
    old_text: str = Field(min_length=1)
    new_text: str
    replace_all: bool = False


class FileMutationResponse(BaseModel):
    """Confirmation payload after writing or editing a workspace file."""

    path: str
    bytes_written: int = Field(ge=0)
    replacements: int = Field(default=1, ge=0)


class FileEntry(BaseModel):
    """Directory entry returned by workspace listing."""

    path: str
    is_dir: bool
    size: int = Field(ge=0)


class FileSearchRequest(BaseModel):
    """Text/regex search request inside workspace files."""

    pattern: str = Field(min_length=1)
    path: str = "."
    glob: str | None = None
    max_matches: int = Field(default=100, ge=1, le=1000)


class FileSearchMatch(BaseModel):
    """Single line match returned by workspace file search."""

    path: str
    line: int = Field(ge=1)
    text: str


class DocExtractRequest(BaseModel):
    """Document extraction request for PDF, DOCX, XLSX, PPTX, or CSV files."""

    path: str = Field(min_length=1)
    max_chars: int = Field(default=100_000, ge=100, le=500_000)


class DocExtractResponse(BaseModel):
    """Extracted plain/markdown text with structural metadata."""

    path: str
    format: str
    text: str
    pages_or_sheets: int = Field(ge=0)
    truncated: bool = False


class BrowserActionRequest(BaseModel):
    """Browser navigation/interaction command executed by Chromium controller."""

    action: Literal["navigate", "click", "type", "scroll", "key", "snapshot", "close"]
    url: str | None = None
    index: int | None = Field(default=None, ge=0)
    selector: str | None = None
    text: str | None = None
    delta_y: int = 400
    key: str | None = None


class BrowserActionResponse(BaseModel):
    """Result from browser action including optional DOM elements and JPEG base64."""

    ok: bool = True
    url: str = ""
    title: str = ""
    elements: list[dict[str, Any]] = Field(default_factory=list)
    screenshot_b64: str | None = None
    console_errors: list[str] = Field(default_factory=list)


class PythonRunRequest(BaseModel):
    """Subprocess Python execution request with Agg Matplotlib chart capture."""

    code: str = Field(min_length=1)
    timeout_s: int = Field(default=60, gt=0, le=300)
    cwd: str = "/workspace"


class PythonRunResponse(BaseModel):
    """Python execution stdout/stderr and generated workspace artifact paths."""

    exit_code: int
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False
    artifacts: list[str] = Field(default_factory=list)


class SnapshotCreateRequest(BaseModel):
    """Request to archive workspace state into a compressed tar archive."""

    output_path: str = Field(min_length=1)
    extra_excludes: list[str] = Field(default_factory=list)


class SnapshotResponse(BaseModel):
    """Summary returned after creating or restoring a workspace snapshot."""

    archive_path: str
    file_count: int = Field(ge=0)
    bytes_total: int = Field(ge=0)


class HealthStatusResponse(BaseModel):
    """Health and resource usage telemetry returned by /health and /metrics."""

    status: Literal["ok"] = "ok"
    uptime_s: float = Field(ge=0.0)
    workspace_exists: bool
    limits: ResourceLimits = Field(default_factory=ResourceLimits)
    memory_used_mb: float = Field(default=0.0, ge=0.0)
    memory_total_mb: float = Field(default=0.0, ge=0.0)
    disk_free_mb: float = Field(default=0.0, ge=0.0)
    load_avg_1m: float = Field(default=0.0, ge=0.0)


__all__ = [
    "BackgroundJobStatus",
    "BrowserActionRequest",
    "BrowserActionResponse",
    "DocExtractRequest",
    "DocExtractResponse",
    "ExecRequest",
    "ExecResult",
    "FileEditRequest",
    "FileEntry",
    "FileMutationResponse",
    "FileReadRequest",
    "FileReadResponse",
    "FileSearchMatch",
    "FileSearchRequest",
    "FileWriteRequest",
    "HealthStatusResponse",
    "PtyOpenRequest",
    "PtyReadRequest",
    "PtySessionResponse",
    "PtyWriteRequest",
    "PythonRunRequest",
    "PythonRunResponse",
    "SnapshotCreateRequest",
    "SnapshotResponse",
]
