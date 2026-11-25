"""Agent-core billing integration: reserve, settle, and graceful stop.

Callers: agent_core/loop.py, worker/runner.py.
Constraints: Uses exact Decimal math; saves checkpoint on exhaustion.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Protocol

from packages.contracts.common import TaskId
from packages.contracts.events.base import EventType
from packages.contracts.events.lifecycle import BudgetWarning
from packages.contracts.task import TaskStatus
from packages.contracts.tool import EventEmitterPort


class InsufficientCreditsError(RuntimeError):
    """Raised when an owner lacks sufficient available credits to reserve."""

    def __init__(
        self,
        owner: str,
        *,
        required: Decimal,
        available: Decimal,
        task_id: str | None = None,
    ) -> None:
        super().__init__(
            f"Insufficient credits for {owner!r}: "
            f"required={required}, available={available}"
        )
        self.owner, self.required = owner, required
        self.available, self.task_id = available, task_id


class CreditReservePort(Protocol):
    """Protocol for reserving, settling, and releasing task credit holds."""

    async def reserve(
        self, owner: str, amount: Decimal, *, task_id: str, ref: str = ""
    ) -> str: ...
    async def settle(
        self, hold_id: str, actual_amount: Decimal, *, ref: str = ""
    ) -> Decimal: ...
    async def release(self, hold_id: str, *, ref: str = "") -> Decimal: ...
    async def available_credits(self, owner: str) -> Decimal: ...


class CheckpointSaverPort(Protocol):
    """Protocol for persisting task checkpoint state before graceful credit stop."""

    async def save_checkpoint(self, task_id: TaskId, state: dict[str, Any]) -> None: ...


@dataclass(slots=True)
class BillingHoldHandle:
    """Active credit reservation handle bound to a single task execution."""

    hold_id: str
    owner: str
    task_id: TaskId
    reserved_amount: Decimal
    consumed_amount: Decimal = Decimal("0")
    settled: bool = False

    @property
    def remaining(self) -> Decimal:
        """Return unconsumed credits remaining in this hold."""
        return max(Decimal("0"), self.reserved_amount - self.consumed_amount)


@dataclass(frozen=True, slots=True)
class BillingFlowOutcome:
    """Result of a billing flow lifecycle operation."""

    status: TaskStatus
    hold_id: str | None = None
    reserved: Decimal = Decimal("0")
    settled: Decimal = Decimal("0")
    released: Decimal = Decimal("0")
    stopped_gracefully: bool = False
    checkpoint_saved: bool = False
    reason: str = ""


def _settled_outcome(
    handle: BillingHoldHandle, status: TaskStatus
) -> BillingFlowOutcome:
    return BillingFlowOutcome(
        status=status,
        hold_id=handle.hold_id,
        reserved=handle.reserved_amount,
        settled=handle.consumed_amount,
    )


class BillingFlow:
    """Coordinates credit reserve -> incremental metering -> settle / graceful stop."""

    def __init__(self, reserve_port: CreditReservePort) -> None:
        self._reserve = reserve_port

    async def start_task(
        self,
        *,
        owner: str,
        task_id: TaskId | str,
        estimated_credits: Decimal,
        emitter: EventEmitterPort | None = None,
    ) -> tuple[BillingHoldHandle | None, BillingFlowOutcome]:
        """Reserve estimated credits before starting a task."""
        tid = TaskId(str(task_id))
        if estimated_credits <= Decimal("0"):
            handle = BillingHoldHandle(
                hold_id="", owner=owner, task_id=tid, reserved_amount=Decimal("0")
            )
            return handle, BillingFlowOutcome(status=TaskStatus.running, hold_id="")
        available = await self._reserve.available_credits(owner)
        if available < estimated_credits:
            await self._emit_warning(
                emitter, task_id=tid, spent=Decimal("0"), limit=available
            )
            return None, BillingFlowOutcome(
                status=TaskStatus.waiting_user,
                stopped_gracefully=True,
                reason="insufficient_credits",
            )
        hold_id = await self._reserve.reserve(
            owner, estimated_credits, task_id=tid, ref=f"task:{tid}:reserve"
        )
        handle = BillingHoldHandle(
            hold_id=hold_id, owner=owner, task_id=tid, reserved_amount=estimated_credits
        )
        return handle, BillingFlowOutcome(
            status=TaskStatus.running, hold_id=hold_id, reserved=estimated_credits
        )

    async def record_usage(
        self,
        handle: BillingHoldHandle,
        delta_credits: Decimal,
        *,
        checkpoint_saver: CheckpointSaverPort | None = None,
        checkpoint_state: dict[str, Any] | None = None,
        emitter: EventEmitterPort | None = None,
    ) -> BillingFlowOutcome:
        """Record usage; save checkpoint and stop gracefully if exhausted."""
        if handle.settled:
            return BillingFlowOutcome(
                status=TaskStatus.waiting_user,
                hold_id=handle.hold_id,
                stopped_gracefully=True,
                reason="hold_already_settled",
            )
        projected = handle.consumed_amount + delta_credits
        if projected > handle.reserved_amount:
            return await self._stop_on_exhaustion(
                handle,
                delta_credits=delta_credits,
                checkpoint_saver=checkpoint_saver,
                checkpoint_state=checkpoint_state,
                emitter=emitter,
            )
        handle.consumed_amount = projected
        if handle.reserved_amount > Decimal("0") and (
            handle.consumed_amount * Decimal("100") / handle.reserved_amount
            >= Decimal("80")
        ):
            await self._emit_warning(
                emitter,
                task_id=handle.task_id,
                spent=handle.consumed_amount,
                limit=handle.reserved_amount,
            )
        return BillingFlowOutcome(
            status=TaskStatus.running,
            hold_id=handle.hold_id,
            reserved=handle.reserved_amount,
            settled=handle.consumed_amount,
        )

    async def _settle(
        self, handle: BillingHoldHandle, amount: Decimal, suffix: str
    ) -> Decimal:
        if not handle.hold_id:
            return Decimal("0")
        return await self._reserve.settle(
            handle.hold_id, amount, ref=f"task:{handle.task_id}:{suffix}"
        )

    async def _stop_on_exhaustion(
        self,
        handle: BillingHoldHandle,
        *,
        delta_credits: Decimal,
        checkpoint_saver: CheckpointSaverPort | None,
        checkpoint_state: dict[str, Any] | None,
        emitter: EventEmitterPort | None,
    ) -> BillingFlowOutcome:
        saved = False
        if checkpoint_saver is not None:
            state = checkpoint_state or {
                "task_id": handle.task_id,
                "consumed_credits": str(handle.consumed_amount),
                "pending_delta": str(delta_credits),
            }
            await checkpoint_saver.save_checkpoint(handle.task_id, state)
            saved = True
        settled = await self._settle(handle, handle.consumed_amount, "exhausted")
        handle.settled = True
        released = max(Decimal("0"), handle.reserved_amount - settled)
        await self._emit_warning(
            emitter,
            task_id=handle.task_id,
            spent=handle.consumed_amount,
            limit=handle.reserved_amount,
        )
        return BillingFlowOutcome(
            status=TaskStatus.waiting_user,
            hold_id=handle.hold_id,
            reserved=handle.reserved_amount,
            settled=settled,
            released=released,
            stopped_gracefully=True,
            checkpoint_saved=saved,
            reason="credits_exhausted",
        )

    async def finish_task(
        self, handle: BillingHoldHandle, *, actual_credits: Decimal | None = None
    ) -> BillingFlowOutcome:
        """Settle final task cost and release any unused reserved credits."""
        if handle.settled:
            return _settled_outcome(handle, TaskStatus.done)
        raw = handle.consumed_amount if actual_credits is None else actual_credits
        final_amt = min(max(Decimal("0"), raw), handle.reserved_amount)
        settled = await self._settle(handle, final_amt, "finish")
        handle.consumed_amount, handle.settled = final_amt, True
        return BillingFlowOutcome(
            status=TaskStatus.done,
            hold_id=handle.hold_id,
            reserved=handle.reserved_amount,
            settled=settled,
            released=max(Decimal("0"), handle.reserved_amount - settled),
        )

    async def abort_task(self, handle: BillingHoldHandle) -> BillingFlowOutcome:
        """Release remaining hold on task failure or cancellation."""
        if handle.settled:
            return _settled_outcome(handle, TaskStatus.cancelled)
        released = (
            await self._reserve.release(
                handle.hold_id, ref=f"task:{handle.task_id}:abort"
            )
            if handle.hold_id
            else Decimal("0")
        )
        handle.settled = True
        return BillingFlowOutcome(
            status=TaskStatus.cancelled,
            hold_id=handle.hold_id,
            reserved=handle.reserved_amount,
            settled=Decimal("0"),
            released=released,
        )

    @staticmethod
    async def _emit_warning(
        emitter: EventEmitterPort | None,
        *,
        task_id: TaskId,
        spent: Decimal,
        limit: Decimal,
    ) -> None:
        if emitter is None:
            return
        payload = BudgetWarning(
            pct=95,
            spent_usd=spent.quantize(Decimal("0.01")),
            limit_usd=limit.quantize(Decimal("0.01")),
        ).model_dump(mode="json")
        await emitter.emit(task_id, EventType.budget_warning, payload)


__all__ = [
    "BillingFlow",
    "BillingFlowOutcome",
    "BillingHoldHandle",
    "CheckpointSaverPort",
    "CreditReservePort",
    "InsufficientCreditsError",
]
