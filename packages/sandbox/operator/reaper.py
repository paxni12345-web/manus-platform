"""Operator reaper for stuck, orphaned, or TTL-expired sandbox Pods.

Callers: Operator periodic loop and reaper unit tests.
Constraints: Pure Python + OperatorClusterClient; zero static kopf import.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from packages.sandbox.operator.handlers import (
    InMemoryClusterClient,
    OperatorClusterClient,
)
from packages.sandbox.operator.metrics import OperatorMetrics


@dataclass(frozen=True, slots=True)
class ReapReport:
    """Summary of pods inspected and deleted during a reap sweep."""

    inspected: int
    reaped_pods: tuple[str, ...]
    reasons: dict[str, str]


def _parse_iso(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


class OperatorReaper:
    """Identifies and deletes orphaned, stuck, or expired sandbox Pods."""

    def __init__(
        self,
        cluster: OperatorClusterClient | None = None,
        metrics: OperatorMetrics | None = None,
        *,
        pending_grace_seconds: int = 300,
    ) -> None:
        self.cluster: OperatorClusterClient = cluster or InMemoryClusterClient()
        self.metrics = metrics or OperatorMetrics()
        self._pending_grace_seconds = pending_grace_seconds

    async def reap_namespace(
        self,
        namespace: str,
        *,
        active_claim_sandbox_ids: set[str] | None = None,
        now: datetime | None = None,
    ) -> ReapReport:
        """Sweep namespace and delete expired, stuck, or orphaned sandbox Pods."""
        current_time = now or datetime.now(UTC)
        pods = await self.cluster.list_pods(namespace)
        reaped: list[str] = []
        reasons: dict[str, str] = {}

        for pod in pods:
            meta = pod.get("metadata", {})
            name = str(meta.get("name", ""))
            labels = meta.get("labels", {})
            annotations = meta.get("annotations", {})
            status = pod.get("status", {})
            phase = str(status.get("phase", ""))
            sbx_id = str(labels.get("manus.ai/sandbox-id", ""))
            is_pool = bool(labels.get("manus.ai/pool"))

            reason: str | None = None
            expires_at = _parse_iso(annotations.get("manus.ai/expires-at"))
            created_at = _parse_iso(meta.get("creationTimestamp"))

            if expires_at is not None and current_time >= expires_at:
                reason = "ttl_expired"
            elif (
                active_claim_sandbox_ids is not None
                and not is_pool
                and sbx_id
                and sbx_id not in active_claim_sandbox_ids
            ):
                reason = "orphaned_pod"
            elif phase in {"Failed", "Succeeded"}:
                reason = f"terminal_phase:{phase.lower()}"
            elif phase == "Pending" and created_at is not None:
                age = (current_time - created_at).total_seconds()
                if age > self._pending_grace_seconds:
                    reason = "stuck_pending"

            if reason is not None and name:
                await self.cluster.delete("Pod", name, namespace)
                reaped.append(name)
                reasons[name] = reason

        if reaped:
            self.metrics.inc_reaped(len(reaped))
        return ReapReport(
            inspected=len(pods),
            reaped_pods=tuple(reaped),
            reasons=reasons,
        )


__all__ = ["OperatorReaper", "ReapReport"]
