"""In-process fake GitHub REST API server (repos, issues, pull requests)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field


class GitHubIssueIn(BaseModel):
    """Payload for creating a GitHub issue."""

    title: str
    body: str = ""
    labels: list[str] = Field(default_factory=list)


class FakeGitHubState:
    """In-memory GitHub repository, issues, and PRs."""

    def __init__(self) -> None:
        self.repos: dict[str, dict[str, Any]] = {
            "acme/demo": {
                "full_name": "acme/demo",
                "private": False,
                "default_branch": "main",
            }
        }
        self.issues: dict[str, list[dict[str, Any]]] = {"acme/demo": []}
        self.pulls: dict[str, list[dict[str, Any]]] = {"acme/demo": []}


def create_fake_github_app(
    state: FakeGitHubState | None = None,
) -> tuple[FastAPI, FakeGitHubState]:
    """Build a FastAPI fake GitHub API server."""
    st = state or FakeGitHubState()
    app = FastAPI(title="FakeGitHub")

    @app.get("/repos/{owner}/{repo}")
    def get_repo(owner: str, repo: str) -> dict[str, Any]:
        key = f"{owner}/{repo}"
        if key not in st.repos:
            raise HTTPException(status_code=404, detail="Not Found")
        return st.repos[key]

    @app.get("/repos/{owner}/{repo}/issues")
    def list_issues(owner: str, repo: str) -> list[dict[str, Any]]:
        return st.issues.get(f"{owner}/{repo}", [])

    @app.post("/repos/{owner}/{repo}/issues")
    def create_issue(owner: str, repo: str, req: GitHubIssueIn) -> dict[str, Any]:
        key = f"{owner}/{repo}"
        if key not in st.repos:
            raise HTTPException(status_code=404, detail="Not Found")
        bucket = st.issues.setdefault(key, [])
        issue = {"number": len(bucket) + 1, "state": "open", **req.model_dump()}
        bucket.append(issue)
        return issue

    @app.get("/repos/{owner}/{repo}/pulls")
    def list_pulls(owner: str, repo: str) -> list[dict[str, Any]]:
        return st.pulls.get(f"{owner}/{repo}", [])

    return app, st
