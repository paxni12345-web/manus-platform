"""GitHub REST API Pydantic schemas and normalizers.

Callers: GitHubClient and GitHubConnector tool handlers.
Constraints: Pure data models and normalizers; no network I/O.
"""

from __future__ import annotations

import base64
from typing import Any

from pydantic import BaseModel


class GitHubCodeMatch(BaseModel):
    """Normalized GitHub code search item."""

    name: str = ""
    path: str = ""
    repository: str = ""
    html_url: str = ""


class GitHubFileContent(BaseModel):
    """Normalized GitHub repository file content."""

    path: str = ""
    sha: str = ""
    size: int = 0
    content: str = ""


class GitHubIssue(BaseModel):
    """Normalized GitHub issue or pull request summary."""

    number: int
    title: str = ""
    state: str = ""
    body: str = ""
    html_url: str = ""
    user: str = ""


class GitHubComment(BaseModel):
    """Normalized GitHub issue/PR comment."""

    id: int
    body: str = ""
    html_url: str = ""


def _decode_content(raw_content: str, encoding: str) -> str:
    if not raw_content or encoding != "base64":
        return raw_content
    try:
        cleaned = raw_content.replace("\n", "")
        return base64.b64decode(cleaned.encode("ascii")).decode(
            "utf-8", errors="replace"
        )
    except Exception:
        return ""


def normalize_code_match(raw: dict[str, Any]) -> GitHubCodeMatch:
    """Normalize a GitHub code search item."""
    repo = raw.get("repository")
    repo_name = (
        str(repo.get("full_name", "")) if isinstance(repo, dict) else str(repo or "")
    )
    return GitHubCodeMatch(
        name=str(raw.get("name", "")),
        path=str(raw.get("path", "")),
        repository=repo_name,
        html_url=str(raw.get("html_url", "")),
    )


def normalize_file_content(raw: dict[str, Any]) -> GitHubFileContent:
    """Normalize a GitHub contents API payload."""
    decoded = _decode_content(str(raw.get("content", "")), str(raw.get("encoding", "")))
    return GitHubFileContent(
        path=str(raw.get("path", "")),
        sha=str(raw.get("sha", "")),
        size=int(raw.get("size", 0)),
        content=decoded,
    )


def normalize_issue(raw: dict[str, Any]) -> GitHubIssue:
    """Normalize a GitHub issue or pull request payload."""
    user = raw.get("user")
    login = str(user.get("login", "")) if isinstance(user, dict) else ""
    return GitHubIssue(
        number=int(raw.get("number", 0)),
        title=str(raw.get("title", "")),
        state=str(raw.get("state", "")),
        body=str(raw.get("body") or ""),
        html_url=str(raw.get("html_url", "")),
        user=login,
    )


__all__ = [
    "GitHubCodeMatch",
    "GitHubComment",
    "GitHubFileContent",
    "GitHubIssue",
    "normalize_code_match",
    "normalize_file_content",
    "normalize_issue",
]
