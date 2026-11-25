"""E-discovery search across tasks, files, and chats with RBAC and mandatory audit."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal, Protocol


class AuditSink(Protocol):
    """Protocol for recording mandatory e-discovery audit events."""

    def emit(self, event: Mapping[str, Any]) -> None:
        """Record an audit event."""
        ...


@dataclass(frozen=True, slots=True)
class SearchableItem:
    """Indexed item across tasks, files, or chats."""

    item_id: str
    org_id: str
    kind: Literal["task", "file", "chat"]
    user_id: str
    content: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class EdiscoveryQuery:
    """Filter criteria for e-discovery search."""

    org_id: str
    keyword: str = ""
    user_id: str | None = None
    kinds: tuple[Literal["task", "file", "chat"], ...] = ("task", "file", "chat")
    start_at: datetime | None = None
    end_at: datetime | None = None


_ALLOWED_ROLES = frozenset({"legal_counsel", "compliance_officer", "ediscovery_admin"})


class EdiscoveryPermissionError(PermissionError):
    """Raised when an actor without e-discovery privileges attempts a search."""


class EdiscoverySearchService:
    """Authorized cross-corpus e-discovery search with mandatory audit logging."""

    def __init__(self, audit_sink: AuditSink) -> None:
        self._audit_sink = audit_sink

    def search(
        self,
        *,
        actor_id: str,
        actor_roles: set[str] | frozenset[str],
        query: EdiscoveryQuery,
        corpus: list[SearchableItem],
    ) -> list[SearchableItem]:
        """Search corpus if authorized, emitting an audit record on every attempt."""
        authorized = bool(set(actor_roles) & _ALLOWED_ROLES)
        if not authorized:
            self._audit_sink.emit(
                {
                    "event": "ediscovery_search_denied",
                    "actor_id": actor_id,
                    "org_id": query.org_id,
                    "keyword": query.keyword,
                    "timestamp": datetime.now(tz=UTC).isoformat(),
                    "result_count": 0,
                }
            )
            raise EdiscoveryPermissionError(
                f"Actor '{actor_id}' lacks e-discovery search role"
            )

        kw = query.keyword.lower()
        results: list[SearchableItem] = []
        for item in corpus:
            if item.org_id != query.org_id:
                continue
            if item.kind not in query.kinds:
                continue
            if query.user_id is not None and item.user_id != query.user_id:
                continue
            if query.start_at is not None and item.created_at < query.start_at:
                continue
            if query.end_at is not None and item.created_at > query.end_at:
                continue
            if kw and kw not in item.content.lower():
                continue
            results.append(item)

        self._audit_sink.emit(
            {
                "event": "ediscovery_search",
                "actor_id": actor_id,
                "org_id": query.org_id,
                "keyword": query.keyword,
                "user_id": query.user_id,
                "kinds": list(query.kinds),
                "result_count": len(results),
                "timestamp": datetime.now(tz=UTC).isoformat(),
            }
        )
        return results


__all__ = [
    "AuditSink",
    "EdiscoveryPermissionError",
    "EdiscoveryQuery",
    "EdiscoverySearchService",
    "SearchableItem",
]
