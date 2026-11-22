"""Integration test: inbound webhook -> HMAC verify -> trigger match -> task."""

from __future__ import annotations

import hashlib
import hmac

import pytest

from apps.worker.trigger_ingest_worker import TriggerIngestWorker
from packages.contracts.common import TaskId, new_task_id, new_ulid
from packages.contracts.schedule import Trigger, TriggerType
from packages.scheduler.trigger_registry import TriggerRegistry
from packages.scheduler.triggers.webhook import (
    WebhookDedupeStore,
    verify_webhook_trigger,
)


class _Creator:
    def __init__(self) -> None:
        self.tasks: list[str] = []

    async def create_triggered_task(
        self, *, trigger: Trigger, prompt: str, event_id: str
    ) -> TaskId:
        _ = (trigger, event_id)
        self.tasks.append(prompt)
        return new_task_id()


@pytest.mark.integration
async def test_webhook_trigger_end_to_end() -> None:
    secret = "whsec_int_secret"
    body = b'{"event":"pr.opened","repo":"manus"}'
    sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()

    trig = Trigger(
        id=new_ulid(),
        owner_id=new_ulid(),
        type=TriggerType.webhook,
        filter={"field": "event", "op": "eq", "value": "pr.opened"},
        prompt_template="Review PR on {{repo}}",
    )
    reg = TriggerRegistry()
    reg.register(trig)
    creator = _Creator()
    worker = TriggerIngestWorker(registry=reg, task_creator=creator)

    verified = verify_webhook_trigger(
        trigger_id=trig.id,
        secret=secret,
        signature_header=sig,
        raw_body=body,
        idempotency_key="wh-1",
        dedupe_store=WebhookDedupeStore(),
    )
    assert verified.duplicate is False

    created = await worker.process_event(
        trigger_type=TriggerType.webhook,
        event_id=verified.idempotency_key,
        payload=verified.payload,
    )
    assert len(created) == 1
    assert 'untrusted="true"' in creator.tasks[0]
