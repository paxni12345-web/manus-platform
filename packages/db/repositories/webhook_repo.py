"""Async repository for outbound webhook endpoints and delivery retries.

Callers: Webhook delivery worker, API webhook_endpoints router, and UnitOfWork.
Constraints: Stores secret_hash only; due_retries orders by next_retry_at.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.webhook_out import DeliveryStatus
from packages.db.models.webhook_delivery import WebhookDeliveryModel
from packages.db.models.webhook_endpoint import WebhookEndpointModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount


class WebhookRepository(BaseRepo[WebhookEndpointModel]):
    """Repository managing outbound webhook subscriptions and delivery state."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, WebhookEndpointModel)

    async def create_endpoint(
        self,
        *,
        owner_type: str,
        owner_id: str,
        url: str,
        secret_hash: str,
        events: Sequence[str] = (),
        active: bool = True,
        endpoint_id: str | None = None,
    ) -> WebhookEndpointModel:
        """Register a new outbound webhook endpoint."""
        ep = WebhookEndpointModel(
            id=endpoint_id or new_ulid(),
            owner_type=owner_type,
            owner_id=owner_id,
            url=url,
            secret_hash=secret_hash,
            events=list(events),
            active=active,
        )
        return await self.add(ep)

    async def list_endpoints(
        self, owner_type: str, owner_id: str, *, only_active: bool = False
    ) -> list[WebhookEndpointModel]:
        """List webhook endpoints owned by owner_type/owner_id."""
        stmt = select(WebhookEndpointModel).where(
            WebhookEndpointModel.owner_type == owner_type,
            WebhookEndpointModel.owner_id == owner_id,
        )
        if only_active:
            stmt = stmt.where(WebhookEndpointModel.active.is_(True))
        stmt = stmt.order_by(WebhookEndpointModel.created_at.desc())
        return list((await self.session.scalars(stmt)).all())

    async def delete_endpoint(
        self, endpoint_id: str, *, owner_type: str, owner_id: str
    ) -> bool:
        """Delete an owner-scoped webhook endpoint."""
        stmt = delete(WebhookEndpointModel).where(
            WebhookEndpointModel.id == endpoint_id,
            WebhookEndpointModel.owner_type == owner_type,
            WebhookEndpointModel.owner_id == owner_id,
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))

    async def enqueue_delivery(
        self,
        *,
        endpoint_id: str,
        event_id: str,
        next_retry_at: datetime | None = None,
        delivery_id: str | None = None,
    ) -> WebhookDeliveryModel:
        """Create a pending webhook delivery record."""
        delivery = WebhookDeliveryModel(
            id=delivery_id or new_ulid(),
            endpoint_id=endpoint_id,
            event_id=event_id,
            attempt=1,
            status=DeliveryStatus.pending.value,
            next_retry_at=next_retry_at,
        )
        self.session.add(delivery)
        await self.session.flush()
        return delivery

    async def record_attempt(
        self,
        delivery_id: str,
        *,
        status: str,
        attempt: int,
        response_code: int | None = None,
        next_retry_at: datetime | None = None,
    ) -> bool:
        """Update delivery status, attempt count, response code, and retry time."""
        stmt = (
            update(WebhookDeliveryModel)
            .where(WebhookDeliveryModel.id == delivery_id)
            .values(
                status=status,
                attempt=attempt,
                response_code=response_code,
                next_retry_at=next_retry_at,
            )
            .execution_options(synchronize_session=False)
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))

    async def due_retries(
        self, *, now: datetime | None = None, limit: int = 50
    ) -> list[WebhookDeliveryModel]:
        """Fetch pending/retrying deliveries due for dispatch."""
        cutoff = now or utc_now()
        stmt = (
            select(WebhookDeliveryModel)
            .where(
                WebhookDeliveryModel.status.in_(
                    (DeliveryStatus.pending.value, DeliveryStatus.failed.value)
                ),
                or_(
                    WebhookDeliveryModel.next_retry_at.is_(None),
                    WebhookDeliveryModel.next_retry_at <= cutoff,
                ),
            )
            .order_by(WebhookDeliveryModel.created_at.asc())
            .limit(limit)
        )
        return list((await self.session.scalars(stmt)).all())

    async def list_deliveries(
        self, endpoint_id: str, *, limit: int = 50
    ) -> list[WebhookDeliveryModel]:
        """List recent deliveries for an endpoint."""
        stmt = (
            select(WebhookDeliveryModel)
            .where(WebhookDeliveryModel.endpoint_id == endpoint_id)
            .order_by(WebhookDeliveryModel.created_at.desc())
            .limit(limit)
        )
        return list((await self.session.scalars(stmt)).all())


__all__ = ["WebhookRepository"]
