"""Unit tests for workspace deliverable collection, deduplication, and signing."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from packages.agent_core.deliverables import (
    DeliverableKind,
    DeliverablesCollector,
    classify_deliverable,
    deduplicate_deliverable_refs,
    normalize_deliverable_path,
)
from packages.agent_core.state import AgentRuntimeState
from packages.contracts.common import TaskId, new_file_id, new_task_id
from packages.contracts.errors import AppError
from packages.contracts.files import FileRef
from packages.contracts.tool import DeliverableSpec
from packages.security.signed_urls import validate_signed_url


@dataclass
class _RepoRow:
    id: str
    task_id: str
    path: str
    is_deliverable: bool = True


class FakeFileRepo:
    """In-memory FileRepoPort tracking upsert and deliverable flags."""

    def __init__(self) -> None:
        self.rows: dict[tuple[str, str], _RepoRow] = {}
        self.marked: list[tuple[str, bool]] = []

    async def upsert_by_path(self, **kwargs: Any) -> _RepoRow:
        tid, path = str(kwargs["task_id"]), str(kwargs["path"])
        fid = str(kwargs.get("file_id") or new_file_id())
        row = _RepoRow(
            id=fid,
            task_id=tid,
            path=path,
            is_deliverable=bool(kwargs.get("is_deliverable", True)),
        )
        self.rows[(tid, path)] = row
        return row

    async def mark_deliverable(
        self, f: str, *, is_deliverable: bool = True
    ) -> _RepoRow:
        self.marked.append((f, is_deliverable))
        for row in self.rows.values():
            if row.id == f:
                row.is_deliverable = is_deliverable
                return row
        raise KeyError(f)

    async def get_latest_by_path(self, task_id: str, path: str) -> _RepoRow | None:
        return self.rows.get((task_id, path))


def test_normalize_and_classify_deliverables(tmp_workspace: Path) -> None:
    """Normalizer strips ./ and blocks traversal; classifier maps extensions."""
    assert (
        normalize_deliverable_path("./reports/q1.pdf", workspace_root=tmp_workspace)
        == "reports/q1.pdf"
    )
    with pytest.raises(AppError):
        normalize_deliverable_path("../secret.txt", workspace_root=tmp_workspace)
    with pytest.raises(AppError):
        normalize_deliverable_path("/etc/passwd", workspace_root=tmp_workspace)

    assert classify_deliverable("out/a.md")[0] == DeliverableKind.document
    assert classify_deliverable("out/data.csv")[0] == DeliverableKind.spreadsheet
    assert classify_deliverable("out/deck.pptx")[0] == DeliverableKind.presentation
    assert classify_deliverable("out/pic.png")[0] == DeliverableKind.image
    assert classify_deliverable("out/app.ts") == (
        DeliverableKind.code,
        "text/typescript",
    )


def test_deduplicate_preserves_order_and_merges_metadata() -> None:
    """Repeated paths collapse deterministically while preserving richest metadata."""
    tid = new_task_id()
    hint_ref = FileRef(
        id=new_file_id(),
        task_id=tid,
        path="out/report.md",
        mime="text/markdown",
        size=42,
        storage_key="tasks/x/out/report.md",
    )
    deduped = deduplicate_deliverable_refs(
        [
            "./out/report.md",
            DeliverableSpec(path="out/report.md", description="Main report"),
            hint_ref,
            "out/chart.png",
            "./out/chart.png",
        ]
    )
    assert [row[0] for row in deduped] == ["out/report.md", "out/chart.png"]
    assert deduped[0][1] == "Main report"
    assert deduped[0][2] == hint_ref


async def test_collect_dedups_marks_deliverable_and_signs_urls(
    tmp_workspace: Path, hmac_secret: str
) -> None:
    """Collector deduplicates, flags existing/new FileRepo rows, and signs URLs."""
    (tmp_workspace / "out").mkdir()
    (tmp_workspace / "out" / "report.md").write_text("# Final\n", encoding="utf-8")
    tid: TaskId = new_task_id()
    repo = FakeFileRepo()
    existing = await repo.upsert_by_path(
        task_id=str(tid),
        path="out/report.md",
        is_deliverable=False,
        file_id=str(new_file_id()),
    )
    (tmp_workspace / "out" / "summary.csv").write_text("a,b\n1,2\n", encoding="utf-8")

    collector = DeliverablesCollector(file_repo=repo, workspace_root=tmp_workspace)
    outcome = await collector.collect(
        tid,
        [
            DeliverableSpec(path="out/report.md", description="Report"),
            "./out/report.md",
            "out/summary.csv",
            "out/missing.txt",
            "../outside.txt",
        ],
        signing_secret=hmac_secret,
        base_url="http://api.local",
        user_id="usr_1",
        ttl_seconds=300,
    )

    assert len(outcome.items) == 2
    assert [i.path for i in outcome.items] == ["out/report.md", "out/summary.csv"]
    assert outcome.missing_paths == ("out/missing.txt",)
    assert len(outcome.rejected_paths) == 1
    assert outcome.items[0].file_ref.id == existing.id
    assert outcome.items[0].file_ref.is_deliverable is True
    assert repo.marked == [(existing.id, True)]
    assert repo.rows[(str(tid), "out/summary.csv")].is_deliverable is True

    signed = outcome.items[0].signed_url
    assert signed is not None
    verified = validate_signed_url(signed.url, secret=hmac_secret)
    assert f"/v1/files/{existing.id}" in verified.path
    assert verified.query_params["uid"] == ["usr_1"]


class _SandboxStub:
    task_id = "tsk_stub"

    def __init__(self, files: dict[str, str]) -> None:
        self._files = files

    async def exec_shell(self, command: str, **kw: Any) -> dict[str, Any]:
        return {}

    async def read_file(self, path: str, **kw: Any) -> dict[str, Any]:
        text = self._files[path]
        return {"content": text, "size": len(text.encode("utf-8"))}

    async def write_file(self, path: str, content: str, **kw: Any) -> dict[str, Any]:
        self._files[path] = content
        return {"ok": True}

    async def python_exec(self, code: str, **kw: Any) -> dict[str, Any]:
        return {}

    async def browser(
        self, action: str, payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        return {}

    async def write_stdin(self, session_id: str, data: str) -> dict[str, Any]:
        return {}

    async def kill_session(self, session_id: str) -> dict[str, Any]:
        return {}

    async def list_ports(self) -> list[dict[str, Any]]:
        return []

    async def request(self, method: str, path: str, **kw: Any) -> dict[str, Any]:
        return {}


async def test_collect_from_state_and_sandbox_fallback() -> None:
    """Collector reads via SandboxPort when workspace_root is None and handles state."""
    sandbox = _SandboxStub({"artifacts/data.json": '{"ok": true}'})
    tid = new_task_id()
    state = AgentRuntimeState(task_id=tid, artifacts=["artifacts/data.json"])

    collector = DeliverablesCollector(sandbox=sandbox)
    outcome = await collector.collect_from_state(state)
    assert len(outcome.items) == 1
    assert outcome.items[0].kind == DeliverableKind.data
    assert outcome.items[0].file_ref.size == len('{"ok": true}')
