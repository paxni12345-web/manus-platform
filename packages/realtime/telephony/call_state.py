"""Finite-state call lifecycle machine reusing CallRecord and CallState."""

from __future__ import annotations

from packages.contracts.realtime import CallRecord, CallState

_ALLOWED_TRANSITIONS: dict[CallState, frozenset[CallState]] = {
    CallState.ringing: frozenset(
        {CallState.answered, CallState.completed, CallState.failed}
    ),
    CallState.answered: frozenset(
        {
            CallState.on_hold,
            CallState.transferred,
            CallState.completed,
            CallState.failed,
        }
    ),
    CallState.on_hold: frozenset(
        {
            CallState.answered,
            CallState.transferred,
            CallState.completed,
            CallState.failed,
        }
    ),
    CallState.transferred: frozenset({CallState.completed, CallState.failed}),
    CallState.completed: frozenset(),
    CallState.failed: frozenset(),
}


class CallStateMachine:
    """Enforces valid CallState transitions on a CallRecord."""

    def __init__(self, record: CallRecord) -> None:
        self._record = record

    @property
    def record(self) -> CallRecord:
        """Return the current CallRecord."""
        return self._record

    @property
    def state(self) -> CallState:
        """Return the current CallState."""
        return self._record.state

    def transition(self, target: CallState) -> CallRecord:
        """Transition to target state or raise ValueError if invalid."""
        allowed = _ALLOWED_TRANSITIONS[self._record.state]
        if target not in allowed:
            raise ValueError(
                f"Invalid call state transition: {self._record.state} -> {target}"
            )
        self._record = self._record.model_copy(update={"state": target})
        return self._record
