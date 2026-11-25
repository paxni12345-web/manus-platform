"""Peer-to-peer WebRTC SDP/ICE signaling hub when LiveKit is not used."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

SignalingType = Literal["offer", "answer", "ice_candidate", "bye"]


@dataclass(frozen=True, slots=True)
class SignalingMessage:
    """WebRTC signaling message exchanged between peers."""

    msg_type: SignalingType
    sender_id: str
    target_id: str
    payload: dict[str, Any] = field(default_factory=dict)


class WebRtcSignalingHub:
    """In-memory signaling relay queuing SDP offers/answers and ICE candidates."""

    def __init__(self) -> None:
        self._inboxes: dict[tuple[str, str], list[SignalingMessage]] = {}

    def send(self, room_id: str, message: SignalingMessage) -> None:
        """Deliver a signaling message to target_id in room_id."""
        self._inboxes.setdefault((room_id, message.target_id), []).append(message)

    def poll(self, room_id: str, peer_id: str) -> list[SignalingMessage]:
        """Drain pending signaling messages for peer_id in room_id."""
        return self._inboxes.pop((room_id, peer_id), [])
