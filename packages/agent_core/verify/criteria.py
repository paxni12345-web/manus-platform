"""Versioned AcceptanceCriteria manager with user-lock protection.

Callers: Criteria generator, verifier agent, API/UI criteria endpoints, unit tests.
Constraints: User-edited items are locked and never overwritten or deleted by agents.
"""

from __future__ import annotations

from collections.abc import Sequence
from collections.abc import Set as AbstractSet

from packages.contracts.common import utc_now
from packages.contracts.verify import (
    AcceptanceCriteria,
    CriteriaEditor,
    CriteriaItem,
)


def _is_protected(item: CriteriaItem) -> bool:
    """Return True if an item is locked or authored/edited by a user."""
    return item.locked or item.edited_by == CriteriaEditor.user


class CriteriaManager:
    """Manages versioned AcceptanceCriteria updates with user-lock enforcement."""

    @staticmethod
    def create(
        task_id: str,
        items: Sequence[CriteriaItem],
        *,
        updated_by: CriteriaEditor = CriteriaEditor.agent,
    ) -> AcceptanceCriteria:
        """Create version 1 of AcceptanceCriteria for a task."""
        normalized: list[CriteriaItem] = []
        seen_ids: set[str] = set()
        for item in items:
            if item.id in seen_ids:
                raise ValueError(f"Duplicate criterion id: {item.id!r}")
            seen_ids.add(item.id)
            if updated_by == CriteriaEditor.user:
                normalized.append(
                    item.model_copy(
                        update={"edited_by": CriteriaEditor.user, "locked": True}
                    )
                )
            else:
                normalized.append(item)
        return AcceptanceCriteria(
            task_id=task_id,
            version=1,
            items=normalized,
            updated_by=updated_by,
            updated_at=utc_now(),
        )

    @staticmethod
    def apply_user_edits(
        current: AcceptanceCriteria,
        *,
        upsert: Sequence[CriteriaItem] = (),
        remove_ids: AbstractSet[str] = frozenset(),
    ) -> AcceptanceCriteria:
        """Apply user edits; all upserted items become locked and user-owned."""
        items_by_id: dict[str, CriteriaItem] = {
            item.id: item for item in current.items if item.id not in remove_ids
        }
        order: list[str] = [
            item.id for item in current.items if item.id not in remove_ids
        ]
        for item in upsert:
            locked_item = item.model_copy(
                update={"edited_by": CriteriaEditor.user, "locked": True}
            )
            if item.id not in items_by_id:
                order.append(item.id)
            items_by_id[item.id] = locked_item

        return AcceptanceCriteria(
            task_id=current.task_id,
            version=current.version + 1,
            items=[items_by_id[cid] for cid in order],
            updated_by=CriteriaEditor.user,
            updated_at=utc_now(),
        )

    @staticmethod
    def apply_agent_updates(
        current: AcceptanceCriteria,
        *,
        upsert: Sequence[CriteriaItem] = (),
        remove_ids: AbstractSet[str] = frozenset(),
    ) -> AcceptanceCriteria:
        """Apply agent updates while preserving all user-edited/locked items."""
        items_by_id: dict[str, CriteriaItem] = {}
        order: list[str] = []

        for item in current.items:
            if item.id in remove_ids and not _is_protected(item):
                continue
            items_by_id[item.id] = item
            order.append(item.id)

        for candidate in upsert:
            existing = items_by_id.get(candidate.id)
            if existing is not None and _is_protected(existing):
                continue
            agent_item = candidate.model_copy(
                update={"edited_by": CriteriaEditor.agent, "locked": False}
            )
            if candidate.id not in items_by_id:
                order.append(candidate.id)
            items_by_id[candidate.id] = agent_item

        return AcceptanceCriteria(
            task_id=current.task_id,
            version=current.version + 1,
            items=[items_by_id[cid] for cid in order],
            updated_by=CriteriaEditor.agent,
            updated_at=utc_now(),
        )

    @staticmethod
    def get_item(current: AcceptanceCriteria, item_id: str) -> CriteriaItem | None:
        """Return the criterion with matching ID, or None if absent."""
        for item in current.items:
            if item.id == item_id:
                return item
        return None

    @staticmethod
    def required_items(current: AcceptanceCriteria) -> list[CriteriaItem]:
        """Return all required criteria items in order."""
        return [item for item in current.items if item.required]


__all__ = ["CriteriaManager"]
