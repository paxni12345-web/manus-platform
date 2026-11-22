"""Unit tests for inbound email filter trigger."""

from __future__ import annotations

from packages.contracts.common import new_ulid
from packages.contracts.schedule import Trigger, TriggerType
from packages.scheduler.triggers.email import EmailEvent, match_email_trigger


def test_match_email_trigger() -> None:
    trig = Trigger(
        id=new_ulid(),
        owner_id=new_ulid(),
        type=TriggerType.email,
        filter={"field": "subject", "op": "contains", "value": "Invoice"},
        prompt_template="Process {{subject}}",
    )
    hit = EmailEvent(
        message_id="m1", sender="billing@acme.com", subject="Invoice #1024"
    )
    miss = EmailEvent(message_id="m2", sender="news@acme.com", subject="Newsletter")
    assert match_email_trigger(trig, hit) is True
    assert match_email_trigger(trig, miss) is False
