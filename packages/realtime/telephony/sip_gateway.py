"""SIP trunk gateway adapter for inbound and outbound telephony calls."""

from __future__ import annotations

from dataclasses import dataclass

from packages.contracts.realtime import CallDirection, CallRecord, CallState


@dataclass(frozen=True, slots=True)
class SipTrunkConfig:
    """SIP trunk connection settings."""

    host: str
    port: int = 5060
    transport: str = "tls"
    username: str = ""


class SipGatewayAdapter:
    """Adapter managing SIP call setup, transfer, and teardown."""

    def __init__(self, config: SipTrunkConfig) -> None:
        self.config = config
        self._active_calls: dict[str, CallRecord] = {}

    def accept_inbound(self, from_ref: str, to_ref: str) -> CallRecord:
        """Register an incoming SIP INVITE as a CallRecord."""
        record = CallRecord(
            direction=CallDirection.inbound,
            from_ref=from_ref,
            to_ref=to_ref,
            state=CallState.ringing,
        )
        self._active_calls[record.call_id] = record
        return record

    def initiate_outbound(self, from_ref: str, to_ref: str) -> CallRecord:
        """Initiate an outbound SIP call."""
        record = CallRecord(
            direction=CallDirection.outbound,
            from_ref=from_ref,
            to_ref=to_ref,
            state=CallState.ringing,
        )
        self._active_calls[record.call_id] = record
        return record

    def hangup(self, call_id: str, duration_seconds: int = 0) -> CallRecord:
        """Mark a SIP call as completed."""
        record = self._active_calls[call_id]
        updated = record.model_copy(
            update={
                "state": CallState.completed,
                "duration_seconds": max(0, duration_seconds),
            }
        )
        self._active_calls[call_id] = updated
        return updated

    def get_call(self, call_id: str) -> CallRecord | None:
        """Retrieve a tracked CallRecord by call_id."""
        return self._active_calls.get(call_id)
