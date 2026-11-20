"""Billing webhook signature verification and idempotent subscription plan updates.

Callers: apps.api.routers.webhooks and billing service unit tests.
Constraints: Constant-time HMAC-SHA256 verification; duplicate event_ids are no-ops.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from apps.api.services.quota_service import PLAN_QUOTAS
from packages.config.settings import Settings
from packages.contracts.api import BillingWebhookEvent
from packages.contracts.errors import AppError, ErrorCode

DEFAULT_WEBHOOK_TOLERANCE_SECONDS = 300


@dataclass(frozen=True, slots=True)
class BillingProcessResult:
    """Outcome of processing a verified BillingWebhookEvent."""

    event_id: str
    user_id: str
    previous_plan: str
    effective_plan: str
    deduplicated: bool


def get_webhook_secret(settings: Settings) -> str:
    """Extract billing webhook secret from Settings or raise 401 AppError."""
    sec = settings.auth.billing_webhook_secret
    if sec is None or not sec.get_secret_value().strip():
        raise AppError(
            ErrorCode.AUTH_UNAUTHORIZED,
            "Billing webhook secret is not configured.",
        )
    return sec.get_secret_value()


def compute_webhook_signature(
    raw_body: bytes, secret: str, *, timestamp: int | None = None
) -> str:
    """Compute canonical HMAC-SHA256 webhook signature header value."""
    key = secret.encode("utf-8")
    if timestamp is not None:
        signed_payload = f"{timestamp}.".encode("ascii") + raw_body
        digest = hmac.new(key, signed_payload, hashlib.sha256).hexdigest()
        return f"t={timestamp},v1={digest}"
    digest = hmac.new(key, raw_body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def verify_webhook_signature(
    raw_body: bytes,
    signature_header: str | None,
    secret: str,
    *,
    now: int | None = None,
    tolerance_seconds: int = DEFAULT_WEBHOOK_TOLERANCE_SECONDS,
) -> None:
    """Verify HMAC-SHA256 signature header in constant time, raising 401 if invalid."""
    if not signature_header or not signature_header.strip():
        raise AppError(
            ErrorCode.AUTH_UNAUTHORIZED, "Missing billing webhook signature."
        )
    header = signature_header.strip()
    key = secret.encode("utf-8")

    if "v1=" in header and "t=" in header:
        parts: dict[str, str] = {}
        for item in header.split(","):
            k, _, v = item.strip().partition("=")
            if k and v:
                parts[k] = v
        ts_str = parts.get("t", "")
        sig_hex = parts.get("v1", "")
        if not ts_str.isdigit() or not sig_hex:
            raise AppError(
                ErrorCode.AUTH_UNAUTHORIZED, "Malformed billing webhook signature."
            )
        ts_val = int(ts_str)
        ref_now = now if now is not None else int(time.time())
        if abs(ref_now - ts_val) > tolerance_seconds:
            raise AppError(
                ErrorCode.AUTH_UNAUTHORIZED,
                "Billing webhook signature timestamp expired.",
            )
        expected = hmac.new(
            key, f"{ts_val}.".encode("ascii") + raw_body, hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(expected, sig_hex.lower()):
            raise AppError(
                ErrorCode.AUTH_UNAUTHORIZED, "Invalid billing webhook signature."
            )
        return

    candidate = header.removeprefix("sha256=").strip().lower()
    expected = hmac.new(key, raw_body, hashlib.sha256).hexdigest()
    if not candidate or not hmac.compare_digest(expected, candidate):
        raise AppError(
            ErrorCode.AUTH_UNAUTHORIZED, "Invalid billing webhook signature."
        )


class BillingService:
    """Applies subscription lifecycle events idempotently to user accounts."""

    def __init__(
        self,
        *,
        redis_client: Any = None,
        dedup_ttl_seconds: int = 7 * 86_400,
    ) -> None:
        self._redis = redis_client
        self._ttl = max(300, dedup_ttl_seconds)
        self._processed: dict[str, BillingProcessResult] = {}

    async def _is_duplicate(self, event_id: str) -> bool:
        key = f"manus:billing:evt:{event_id}"
        if self._redis is not None:
            claimed = await self._redis.set(key, "1", ex=self._ttl, nx=True)
            return not bool(claimed)
        return event_id in self._processed

    async def process_webhook_event(
        self,
        uow: Any,
        event: BillingWebhookEvent,
        *,
        ip: str | None = None,
    ) -> BillingProcessResult:
        """Apply a verified BillingWebhookEvent once per event_id."""
        target_plan = event.plan_id.strip().lower()
        if target_plan not in PLAN_QUOTAS:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"Unknown subscription plan_id: {event.plan_id!r}",
            )

        if await self._is_duplicate(event.event_id):
            cached = self._processed.get(event.event_id)
            if cached is not None:
                return BillingProcessResult(
                    event_id=cached.event_id,
                    user_id=cached.user_id,
                    previous_plan=cached.previous_plan,
                    effective_plan=cached.effective_plan,
                    deduplicated=True,
                )
            user = await uow.users.get(event.user_id)
            cur = str(getattr(user, "plan_id", "free")) if user else "free"
            return BillingProcessResult(
                event_id=event.event_id,
                user_id=event.user_id,
                previous_plan=cur,
                effective_plan=cur,
                deduplicated=True,
            )

        user = await uow.users.get(event.user_id)
        if user is None:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"User {event.user_id!r} not found for billing event.",
            )

        prev_plan = str(getattr(user, "plan_id", "free"))
        effective = target_plan if event.status == "active" else "free"
        user.plan_id = effective
        if hasattr(user, "updated_at"):
            user.updated_at = datetime.now(UTC)
        if hasattr(uow, "session") and getattr(uow, "_session", None) is not None:
            await uow.session.flush()

        audit = getattr(uow, "audit", None)
        if audit is not None and hasattr(audit, "record"):
            await audit.record(
                "billing_webhook",
                "billing.plan_updated",
                event.user_id,
                {
                    "event_id": event.event_id,
                    "status": event.status,
                    "previous_plan": prev_plan,
                    "effective_plan": effective,
                },
                ip,
            )

        result = BillingProcessResult(
            event_id=event.event_id,
            user_id=event.user_id,
            previous_plan=prev_plan,
            effective_plan=effective,
            deduplicated=False,
        )
        self._processed[event.event_id] = result
        return result


__all__ = [
    "BillingProcessResult",
    "BillingService",
    "compute_webhook_signature",
    "get_webhook_secret",
    "verify_webhook_signature",
]
