"""Unit tests for EdiscoverySearchService RBAC and mandatory audit logging."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

import pytest

from packages.enterprise.legal.ediscovery_search import (
    EdiscoveryPermissionError,
    EdiscoveryQuery,
    EdiscoverySearchService,
    SearchableItem,
)


class _MemoryAuditSink:
    def __init__(self) -> None:
        self.events: list[Mapping[str, Any]] = []

    def emit(self, event: Mapping[str, Any]) -> None:
        self.events.append(event)


def test_every_ediscovery_search_emits_audit_event() -> None:
    sink = _MemoryAuditSink()
    svc = EdiscoverySearchService(audit_sink=sink)
    now = datetime(2026, 11, 26, 12, 0, tzinfo=UTC)
    corpus = [
        SearchableItem(
            item_id="t1",
            org_id="org_1",
            kind="chat",
            user_id="u1",
            content="Discuss merger terms",
            created_at=now,
        ),
        SearchableItem(
            item_id="t2",
            org_id="org_1",
            kind="file",
            user_id="u2",
            content="Lunch menu",
            created_at=now,
        ),
    ]

    with pytest.raises(EdiscoveryPermissionError):
        svc.search(
            actor_id="viewer_1",
            actor_roles={"member"},
            query=EdiscoveryQuery(org_id="org_1", keyword="merger"),
            corpus=corpus,
        )

    results = svc.search(
        actor_id="counsel_1",
        actor_roles={"legal_counsel"},
        query=EdiscoveryQuery(org_id="org_1", keyword="merger"),
        corpus=corpus,
    )
    assert [r.item_id for r in results] == ["t1"]
    assert len(sink.events) == 2
    assert sink.events[0]["event"] == "ediscovery_search_denied"
    assert sink.events[1]["event"] == "ediscovery_search"
    assert sink.events[1]["result_count"] == 1
