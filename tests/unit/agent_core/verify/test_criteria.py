"""Unit tests for CriteriaManager versioned updates and user-lock protection."""

from __future__ import annotations

import pytest

from packages.agent_core.verify.criteria import CriteriaManager
from packages.contracts.verify import CriteriaEditor, CriteriaItem


def _item(
    cid: str,
    text: str = "Criterion",
    *,
    checker: str = "file_exists",
    required: bool = True,
) -> CriteriaItem:
    return CriteriaItem(id=cid, text=text, checker=checker, required=required)


def test_create_sets_version_one_and_locks_user_items() -> None:
    agent_criteria = CriteriaManager.create("task_1", [_item("c1")])
    assert agent_criteria.version == 1
    assert agent_criteria.updated_by == CriteriaEditor.agent
    assert agent_criteria.items[0].locked is False
    assert agent_criteria.items[0].edited_by == CriteriaEditor.agent

    user_criteria = CriteriaManager.create(
        "task_1", [_item("c1")], updated_by=CriteriaEditor.user
    )
    assert user_criteria.version == 1
    assert user_criteria.updated_by == CriteriaEditor.user
    assert user_criteria.items[0].locked is True
    assert user_criteria.items[0].edited_by == CriteriaEditor.user


def test_create_rejects_duplicate_ids() -> None:
    with pytest.raises(ValueError, match="Duplicate criterion id"):
        CriteriaManager.create("task_1", [_item("c1"), _item("c1")])


def test_user_edits_lock_items_and_agent_cannot_overwrite_or_delete() -> None:
    v1 = CriteriaManager.create(
        "task_1",
        [_item("c1", "Initial"), _item("c2", "Agent item")],
    )
    v2 = CriteriaManager.apply_user_edits(
        v1,
        upsert=[_item("c1", "User locked text"), _item("c3", "User added")],
    )
    assert v2.version == 2
    assert v2.updated_by == CriteriaEditor.user

    c1 = CriteriaManager.get_item(v2, "c1")
    c3 = CriteriaManager.get_item(v2, "c3")
    assert c1 is not None and c1.locked is True
    assert c1.edited_by == CriteriaEditor.user
    assert c3 is not None and c3.locked is True

    # Agent tries to overwrite c1, delete c3, update c2, and add c4
    v3 = CriteriaManager.apply_agent_updates(
        v2,
        upsert=[
            _item("c1", "Agent overwrite attempt"),
            _item("c2", "Agent updated c2"),
            _item("c4", "Agent added c4"),
        ],
        remove_ids={"c1", "c3"},
    )
    assert v3.version == 3
    assert v3.updated_by == CriteriaEditor.agent

    c1_after = CriteriaManager.get_item(v3, "c1")
    c2_after = CriteriaManager.get_item(v3, "c2")
    c3_after = CriteriaManager.get_item(v3, "c3")
    c4_after = CriteriaManager.get_item(v3, "c4")
    assert c1_after is not None and c1_after.text == "User locked text"
    assert c1_after.locked is True
    assert c3_after is not None and c3_after.text == "User added"
    assert c2_after is not None and c2_after.text == "Agent updated c2"
    assert c4_after is not None and c4_after.edited_by == CriteriaEditor.agent


def test_required_items_filters_optional() -> None:
    v1 = CriteriaManager.create(
        "task_1",
        [_item("c1", required=True), _item("c2", required=False)],
    )
    req = CriteriaManager.required_items(v1)
    assert [i.id for i in req] == ["c1"]
