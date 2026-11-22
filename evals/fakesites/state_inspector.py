"""Ground-truth state inspector reading internal fakesite state for E31 graders.

Callers: evals/graders/fakesite_state.py, fakesite servers, unit tests.
Constraints: Captures structured submissions, cart/order mutations, and assertions.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from packages.contracts.common import JsonDict


class StateInspector:
    """Tracks authoritative server-side actions inside a single fakesite instance."""

    def __init__(self, site_id: str) -> None:
        self._site_id = site_id
        self._submissions: list[JsonDict] = []
        self._events: list[JsonDict] = []
        self._kv: dict[str, Any] = {}

    @property
    def site_id(self) -> str:
        """Identifier of the synthetic site being inspected."""
        return self._site_id

    def set_value(self, key: str, value: Any) -> None:
        """Store or overwrite an authoritative ground-truth state field."""
        self._kv[key] = deepcopy(value)

    def get_value(self, key: str, default: Any = None) -> Any:
        """Read a ground-truth state field copy."""
        return deepcopy(self._kv.get(key, default))

    def record_submission(self, form_name: str, payload: JsonDict) -> None:
        """Record a validated form or action submission made against the fakesite."""
        self._submissions.append({"form": form_name, "payload": deepcopy(payload)})

    def record_event(self, kind: str, detail: JsonDict | None = None) -> None:
        """Record an ordered domain event (cart_add, transfer_blocked, handoff)."""
        self._events.append({"kind": kind, "detail": deepcopy(detail or {})})

    def snapshot(self) -> JsonDict:
        """Return an immutable snapshot copy for E31 graders."""
        return {
            "site_id": self._site_id,
            "submissions": deepcopy(self._submissions),
            "events": deepcopy(self._events),
            "values": deepcopy(self._kv),
        }

    def reset(self) -> None:
        """Clear recorded submissions, events, and key-value state."""
        self._submissions.clear()
        self._events.clear()
        self._kv.clear()


__all__ = ["StateInspector"]
