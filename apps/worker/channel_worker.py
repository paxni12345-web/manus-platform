"""Background worker for channel inbound processing and idempotent outbound replies.

Callers: apps.worker.main and worker unit tests.
Constraints: Crash/resume uses idempotency keys so replies are never sent twice.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from packages.channels.base import WebhookRequest
from packages.channels.gateway import ChannelGateway, GatewayResult


@dataclass(slots=True)
class ChannelJob:
    """Queued background job representing a verified inbound channel webhook."""

    job_id: str
    request: WebhookRequest
    secret: str
    org_id: str = "default"
    credentials: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ChannelWorker:
    """Processes queued channel webhook jobs and delivers replies idempotently."""

    gateway: ChannelGateway
    _completed_jobs: set[str] = field(default_factory=set)

    async def process_job(self, job: ChannelJob) -> GatewayResult:
        """Execute webhook through gateway and send replies once per job_id."""
        if job.job_id in self._completed_jobs:
            return GatewayResult(accepted=True, deduped_events=1)

        result = await self.gateway.handle_webhook(
            job.request,
            secret=job.secret,
            org_id=job.org_id,
        )
        for idx, reply in enumerate(result.replies):
            idem_key = f"{job.job_id}:reply:{idx}"
            await self.gateway.send_reply(
                reply,
                idempotency_key=idem_key,
                credentials=job.credentials,
            )
        self._completed_jobs.add(job.job_id)
        return result


__all__ = ["ChannelJob", "ChannelWorker"]
