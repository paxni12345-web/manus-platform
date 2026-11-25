"""Task- and user-scoped WebRTC room manager with participant caps and TTL."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from packages.contracts.common import new_ulid


@dataclass(frozen=True, slots=True)
class RoomConfig:
    """Limits for WebRTC rooms."""

    max_participants: int = 8
    ttl_seconds: int = 3600


@dataclass(slots=True)
class RoomSession:
    """Active or closed WebRTC room bound to a task and owner."""

    room_id: str
    task_id: str
    owner_user_id: str
    created_at: datetime
    expires_at: datetime
    participants: set[str] = field(default_factory=set)
    closed: bool = False


class RoomManager:
    """Manages WebRTC rooms per task/user and closes them on task completion."""

    def __init__(self, config: RoomConfig | None = None) -> None:
        self.config = config or RoomConfig()
        self._rooms: dict[str, RoomSession] = {}

    def create_room(
        self, task_id: str, owner_user_id: str, now: datetime | None = None
    ) -> RoomSession:
        """Create a new room bound to task_id and owner_user_id."""
        ts = now or datetime.now(UTC)
        room = RoomSession(
            room_id=f"room_{new_ulid()}",
            task_id=task_id,
            owner_user_id=owner_user_id,
            created_at=ts,
            expires_at=ts + timedelta(seconds=self.config.ttl_seconds),
            participants={owner_user_id},
        )
        self._rooms[room.room_id] = room
        return room

    def join_room(
        self, room_id: str, user_id: str, now: datetime | None = None
    ) -> RoomSession:
        """Add user_id to room_id if open, unexpired, and under participant cap."""
        room = self._rooms[room_id]
        ts = now or datetime.now(UTC)
        if room.closed or ts >= room.expires_at:
            room.closed = True
            raise PermissionError(f"Room {room_id} is closed or expired")
        if (
            user_id not in room.participants
            and len(room.participants) >= self.config.max_participants
        ):
            raise PermissionError(f"Room {room_id} has reached max_participants")
        room.participants.add(user_id)
        return room

    def close_for_task(self, task_id: str) -> int:
        """Close all rooms belonging to task_id when the task completes."""
        closed_count = 0
        for room in self._rooms.values():
            if room.task_id == task_id and not room.closed:
                room.closed = True
                room.participants.clear()
                closed_count += 1
        return closed_count

    def get_room(self, room_id: str) -> RoomSession | None:
        """Return RoomSession by room_id."""
        return self._rooms.get(room_id)
