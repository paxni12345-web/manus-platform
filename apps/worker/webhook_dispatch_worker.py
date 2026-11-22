"""Background worker dispatching due outbound webhook deliveries.

Callers: apps.worker.main and webhook_dispatch_worker unit tests.
Constraints: Uses WebhookDispatcher + WebhookRepository retry scheduling.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from packages.contracts.common import utc_now
from packages.contracts.webhook_out import DeliveryStatus
from packages.db.repositories.webhook_repo import WebhookRepository
from packages.platform.webhooks_out.dispatcher import WebhookDispatcher
from packages.platform.webhooks_out.events import project_event


class WebhookDispatchWorker:
    """Processes due WebhookDeliveryModel rows and records retry/DLQ state."""

    def __init__(self, dispatcher: WebhookDispatcher) -> None:
        self._dispatcher = dispatcher

    async def process_due(
        self,
        *,
        session: Any,
        secrets_by_endpoint: dict[str, str],
        event_data_by_id: dict[str, dict[str, Any]] | None = None,
        limit: int = 50,
    ) -> dict[str, int]:
        """Dispatch due webhook deliveries and update attempt/retry state."""
        repo = WebhookRepository(session)
        due = await repo.due_retries(limit=limit)
        delivered = 0
        failed = 0
        dead_letter = 0
        events_map = event_data_by_id or {}

        for delivery in due:
            ep = await repo.get(delivery.endpoint_id)
            secret = secrets_by_endpoint.get(delivery.endpoint_id, "")
            if ep is None or not ep.active or not secret:
                await repo.record_attempt(
                    delivery.id,
                    status=DeliveryStatus.dead_letter.value,
                    attempt=delivery.attempt,
                )
                dead_letter += 1
                continue

            payload = project_event(
                event_id=delivery.event_id,
                event_type="webhook.event",
                occurred_at=utc_now().isoformat(),
                data=events_map.get(delivery.event_id, {}),
            )
            res = await self._dispatcher.dispatch(
                url=ep.url, secret=secret, payload=payload, attempt=delivery.attempt
            )
            next_retry = (
                utc_now() + timedelta(seconds=res.next_retry_delay_s)
                if res.next_retry_delay_s is not None
                else None
            )
            await repo.record_attempt(
                delivery.id,
                status=res.status.value,
                attempt=delivery.attempt + 1,
                response_code=res.response_code,
                next_retry_at=next_retry,
            )
            if res.status == DeliveryStatus.delivered:
                delivered += 1
            elif res.status == DeliveryStatus.dead_letter:
                dead_letter += 1
            else:
                failed += 1

        return {"delivered": delivered, "failed": failed, "dead_letter": dead_letter}


__all__ = ["WebhookDispatchWorker"]
