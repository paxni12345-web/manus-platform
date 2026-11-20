"""Unit tests for scripts/cleanup_sandboxes.py."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from packages.contracts.common import SandboxId, TaskId
from packages.contracts.sandbox import SandboxInfo, SandboxStatus
from scripts.cleanup_sandboxes import (
    cleanup_orphan_sandboxes,
    find_orphan_sandboxes,
    main,
)


def _sb(sid: str, ext: str, *, age_s: int = 3600) -> SandboxInfo:
    now = datetime(2026, 11, 15, 12, 0, 0, tzinfo=UTC)
    return SandboxInfo(
        id=SandboxId(sid),
        external_id=ext,
        provider="fake",
        task_id=TaskId(f"task_{sid}"),
        status=SandboxStatus.ready,
        created_at=now - timedelta(seconds=age_s),
    )


class _FakeProvider:
    def __init__(self, items: list[SandboxInfo], fail_id: str | None = None) -> None:
        self.items = items
        self.fail_id = fail_id
        self.deleted: list[str] = []

    async def list(self) -> list[SandboxInfo]:
        return list(self.items)

    async def delete(self, sandbox_id: str) -> None:
        if sandbox_id == self.fail_id:
            raise RuntimeError("delete failed")
        self.deleted.append(sandbox_id)


def test_find_orphan_sandboxes_respects_ids_and_min_age() -> None:
    """Excludes DB-known IDs/external_ids and sandboxes newer than min_age_seconds."""
    ref = datetime(2026, 11, 15, 12, 0, 0, tzinfo=UTC)
    items = [
        _sb("sb_known_id", "ext_1", age_s=7200),
        _sb("sb_known_ext", "ext_known", age_s=7200),
        _sb("sb_fresh_orphan", "ext_fresh", age_s=30),
        _sb("sb_old_orphan", "ext_old", age_s=1800),
    ]
    orphans = find_orphan_sandboxes(
        items,
        {"ext_known"},
        known_db_ids={"sb_known_id"},
        min_age_seconds=300,
        now=ref,
    )
    assert [o.id for o in orphans] == ["sb_old_orphan"]


async def test_cleanup_orphan_sandboxes_dry_run_vs_apply() -> None:
    """Dry-run never deletes; apply deletes orphans and captures partial failures."""
    items = [
        _sb("sb_keep", "ext_keep"),
        _sb("sb_del", "ext_del"),
        _sb("sb_err", "ext_err"),
    ]
    prov = _FakeProvider(items, fail_id="sb_err")

    dry = await cleanup_orphan_sandboxes(
        prov, {"ext_keep"}, dry_run=True, provider_name="fake"
    )
    assert dry.dry_run is True
    assert len(dry.orphans) == 2
    assert prov.deleted == []
    assert dry.to_dict()["orphan_count"] == 2

    applied = await cleanup_orphan_sandboxes(
        prov, {"ext_keep"}, dry_run=False, provider_name="fake"
    )
    assert applied.dry_run is False
    assert applied.deleted_ids == ["sb_del"]
    assert "sb_err" in applied.failed


def test_cleanup_sandboxes_cli_dry_run_json(
    monkeypatch: pytest.MonkeyPatch, capsys: Any, tmp_path: Path
) -> None:
    """CLI outputs clean JSON report and stays dry-run unless --apply is passed."""
    prov = _FakeProvider([_sb("sb_1", "ext_1"), _sb("sb_2", "ext_2")])

    async def _fake_load(
        _url: str, *, provider_name: str | None = None
    ) -> tuple[set[str], set[str]]:
        assert provider_name == "fake"
        return {"sb_1"}, {"ext_1"}

    monkeypatch.setattr("scripts.cleanup_sandboxes._build_provider", lambda _name: prov)
    monkeypatch.setattr(
        "scripts.cleanup_sandboxes.load_known_sandbox_ids_db", _fake_load
    )

    rc = main(
        ["--provider", "fake", "--database-url", f"sqlite:///{tmp_path}/x.db", "--json"]
    )
    assert rc == 0
    assert prov.deleted == []
    data = json.loads(capsys.readouterr().out)
    assert data["dry_run"] is True
    assert data["orphan_count"] == 1
    assert data["orphans"][0]["sandbox_id"] == "sb_2"
