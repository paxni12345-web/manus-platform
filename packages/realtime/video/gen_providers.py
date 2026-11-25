"""Video generation provider adapter requiring credit reservation before invocation."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class VideoGenRequest:
    """Request to generate a video clip via an external provider."""

    user_id: str
    prompt: str
    duration_seconds: int = 5
    estimated_cost: Decimal = Decimal("1.00")


@dataclass(frozen=True, slots=True)
class VideoGenResult:
    """Generated video artifact reference and settled cost."""

    asset_url: str
    cost: Decimal
    provider: str


class CreditReservationStore:
    """Tracks user credit balances and atomic reservations."""

    def __init__(self, balances: dict[str, Decimal] | None = None) -> None:
        self._balances: dict[str, Decimal] = dict(balances or {})

    def reserve(self, user_id: str, amount: Decimal) -> None:
        """Reserve amount from user_id balance or raise PermissionError."""
        if amount < Decimal("0"):
            raise ValueError("Reservation amount must be non-negative")
        bal = self._balances.get(user_id, Decimal("0"))
        if bal < amount:
            raise PermissionError(
                f"Insufficient credits for {user_id}: need {amount}, have {bal}"
            )
        self._balances[user_id] = bal - amount

    def balance(self, user_id: str) -> Decimal:
        """Return remaining available credits for user_id."""
        return self._balances.get(user_id, Decimal("0"))


class VideoGenProvider:
    """Adapter that reserves credits BEFORE calling the external video gen backend."""

    def __init__(
        self,
        credits: CreditReservationStore,
        backend_fn: Callable[[VideoGenRequest], str] | None = None,
        provider_name: str = "veo",
    ) -> None:
        self._credits = credits
        self._backend_fn = backend_fn
        self.provider_name = provider_name

    def generate(self, request: VideoGenRequest) -> VideoGenResult:
        """Reserve credits first; only then invoke the video generation backend."""
        self._credits.reserve(request.user_id, request.estimated_cost)
        asset_url = (
            self._backend_fn(request)
            if self._backend_fn is not None
            else f"s3://renders/{self.provider_name}/{request.user_id}.mp4"
        )
        return VideoGenResult(
            asset_url=asset_url,
            cost=request.estimated_cost,
            provider=self.provider_name,
        )
