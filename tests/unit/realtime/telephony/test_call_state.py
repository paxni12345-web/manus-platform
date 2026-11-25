"""Unit tests for CallStateMachine transitions."""

from __future__ import annotations

import pytest

from packages.contracts.realtime import CallDirection, CallRecord, CallState
from packages.realtime.telephony.call_state import CallStateMachine


def _state(machine: CallStateMachine) -> CallState:
    return machine.state


def test_call_state_transitions() -> None:
    rec = CallRecord(
        direction=CallDirection.inbound,
        from_ref="+66811111111",
        to_ref="+6622222222",
    )
    sm = CallStateMachine(rec)
    assert _state(sm) == CallState.ringing

    sm.transition(CallState.answered)
    sm.transition(CallState.on_hold)
    sm.transition(CallState.answered)
    sm.transition(CallState.completed)
    assert _state(sm) == CallState.completed

    with pytest.raises(ValueError):
        sm.transition(CallState.answered)
