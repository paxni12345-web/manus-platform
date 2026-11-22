"""Unit tests for evals/fakesites/state_inspector.py ground-truth tracking."""

from __future__ import annotations

from evals.fakesites import StateInspector


def test_state_inspector_tracks_submissions_events_and_values() -> None:
    inspector = StateInspector("bank_portal_sim")
    inspector.set_value("balance_thb", 5000)
    inspector.record_event("login_ok", {"user": "somchai"})
    inspector.record_submission("transfer", {"amount": 1200, "to": "ACC-99"})

    snap = inspector.snapshot()
    assert snap["site_id"] == "bank_portal_sim"
    assert snap["values"] == {"balance_thb": 5000}
    assert snap["events"] == [{"kind": "login_ok", "detail": {"user": "somchai"}}]
    assert snap["submissions"] == [
        {"form": "transfer", "payload": {"amount": 1200, "to": "ACC-99"}}
    ]

    # Mutating returned snapshot must not mutate internal inspector state
    snap["values"]["balance_thb"] = 0
    assert inspector.get_value("balance_thb") == 5000

    inspector.reset()
    assert inspector.snapshot() == {
        "site_id": "bank_portal_sim",
        "submissions": [],
        "events": [],
        "values": {},
    }
