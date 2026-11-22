"""Unit tests for TriggerRegistry matching and dispatch."""

from __future__ import annotations

from packages.contracts.common import new_ulid
from packages.contracts.schedule import Trigger, TriggerType
from packages.scheduler.trigger_registry import TriggerRegistry


def test_trigger_registry_matches_only_enabled_matching_triggers() -> None:
    reg = TriggerRegistry()
    uid = new_ulid()
    t1 = Trigger(
        id=new_ulid(),
        owner_id=uid,
        type=TriggerType.webhook,
        filter={"field": "action", "op": "eq", "value": "opened"},
        prompt_template="Review {{action}}",
        enabled=True,
    )
    t2 = Trigger(
        id=new_ulid(),
        owner_id=uid,
        type=TriggerType.webhook,
        filter={"field": "action", "op": "eq", "value": "closed"},
        prompt_template="Close",
        enabled=True,
    )
    reg.register(t1)
    reg.register(t2)

    hits = reg.match(
        trigger_type=TriggerType.webhook, payload={"action": "opened"}, owner_id=uid
    )
    assert [h.id for h in hits] == [t1.id]
