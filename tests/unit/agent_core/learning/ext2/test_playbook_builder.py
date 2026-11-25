"""Unit tests for PlaybookStore verifying user edit and delete."""

from __future__ import annotations

from packages.agent_core.learning.ext2.playbook_builder import PlaybookStore


def test_playbook_can_be_edited_and_deleted_by_owner() -> None:
    store = PlaybookStore()
    pb = store.build_or_update(
        owner_id="user_1",
        title="Thai Accounting Reports",
        preferred_formats=["xlsx", "pdf"],
        glossary={"WHT": "Withholding Tax"},
        guidelines=["Use Buddhist Era dates for local filings"],
    )
    assert pb.title == "Thai Accounting Reports"

    edited = store.build_or_update(
        owner_id="user_1",
        playbook_id=pb.playbook_id,
        title="Thai Tax Reports",
        preferred_formats=["pdf"],
        glossary={"WHT": "Withholding Tax ภ.ง.ด."},
        guidelines=["Use UTC timestamps internally"],
    )
    assert edited.title == "Thai Tax Reports"
    assert edited.preferred_formats == ["pdf"]

    assert store.delete(pb.playbook_id, owner_id="user_2") is False
    assert store.delete(pb.playbook_id, owner_id="user_1") is True
    assert store.get(pb.playbook_id) is None
