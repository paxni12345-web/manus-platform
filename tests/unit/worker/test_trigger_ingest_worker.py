"""Unit tests for TriggerIngestWorker event matching and deduplication."""

from __future__ import annotations

from apps.worker.trigger_ingest_worker import TriggerIngestWorker
from packages.contracts.common import TaskId, new_task_id, new_ulid
from packages.contracts.schedule import Trigger, TriggerType
from packages.scheduler.trigger_registry import TriggerRegistry


class _FakeTriggerCreator:
    def __init__(self) -> None:
        self.prompts: list[str] = []

    async def create_triggered_task(
        self, *, trigger: Trigger, prompt: str, event_id: str
    ) -> TaskId:
        _ = (trigger, event_id)
        self.prompts.append(prompt)
        return new_task_id()


async def test_trigger_ingest_worker_deduplicates_events() -> None:
    reg = TriggerRegistry()
    trig = Trigger(
        id=new_ulid(),
        owner_id=new_ulid(),
        type=TriggerType.webhook,
        filter={"field": "event", "op": "eq", "value": "invoice.paid"},
        prompt_template="Process {{event}}",
    )
    reg.register(trig)
    creator = _FakeTriggerCreator()
    worker = TriggerIngestWorker(registry=reg, task_creator=creator)

    t1 = await worker.process_event(
        trigger_type=TriggerType.webhook,
        event_id="evt-1",
        payload={"event": "invoice.paid", "amount": 500},
    )
    t2 = await worker.process_event(
        trigger_type=TriggerType.webhook,
        event_id="evt-1",
        payload={"event": "invoice.paid", "amount": 500},
    )
    assert len(t1) == 1
    assert t2 == []
    assert 'untrusted="true"' in creator.prompts[0]
