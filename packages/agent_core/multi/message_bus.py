"""Typed inter-agent message bus with rate limits and large-payload spilling."""

from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Callable
from pathlib import Path

from packages.contracts.common import new_ulid
from packages.contracts.multi import AgentMessage, AgentMessageKind


class MessageRateLimitError(RuntimeError):
    """Raised when an agent exceeds its per-window message rate limit."""


class MessageBus:
    """In-memory typed message bus supporting size spilling and rate limiting."""

    def __init__(
        self,
        *,
        max_inline_chars: int = 2048,
        rate_limit_per_sender: int = 50,
        spill_dir: Path | None = None,
        spill_writer: Callable[[str, str], str] | None = None,
    ) -> None:
        self._max_inline_chars = max_inline_chars
        self._rate_limit = rate_limit_per_sender
        self._spill_dir = spill_dir
        self._spill_writer = spill_writer
        self._messages: list[AgentMessage] = []
        self._sender_counts: dict[str, int] = defaultdict(int)
        self._queues: dict[str, deque[AgentMessage]] = defaultdict(deque)
        self._spilled_artifacts: dict[str, str] = {}

    def send(
        self,
        *,
        team_id: str,
        sender_id: str,
        recipient_id: str,
        kind: AgentMessageKind,
        content: str,
        artifact_ref: str | None = None,
    ) -> AgentMessage:
        """Send a typed message, spilling oversized content to an artifact ref."""
        if self._sender_counts[sender_id] >= self._rate_limit:
            raise MessageRateLimitError(
                f"Sender {sender_id!r} exceeded rate limit ({self._rate_limit})."
            )
        self._sender_counts[sender_id] += 1

        final_content = content
        final_ref = artifact_ref
        if len(content.encode("utf-8")) > self._max_inline_chars and final_ref is None:
            final_ref = self._spill_content(content)
            final_content = f"[spilled:{len(content)} chars] {content[:120]}..."

        msg = AgentMessage(
            team_id=team_id,
            sender_id=sender_id,
            recipient_id=recipient_id,
            kind=kind,
            content=final_content,
            artifact_ref=final_ref,
        )
        self._messages.append(msg)
        self._queues[recipient_id].append(msg)
        return msg

    def _spill_content(self, content: str) -> str:
        artifact_id = f"msg_{new_ulid()}.txt"
        if self._spill_writer is not None:
            return self._spill_writer(artifact_id, content)
        if self._spill_dir is not None:
            self._spill_dir.mkdir(parents=True, exist_ok=True)
            target = self._spill_dir / artifact_id
            target.write_text(content, encoding="utf-8")
            return str(target)
        ref = f"artifact://{artifact_id}"
        self._spilled_artifacts[ref] = content
        return ref

    def receive(self, recipient_id: str) -> list[AgentMessage]:
        """Drain and return all pending messages for recipient_id."""
        queue = self._queues[recipient_id]
        drained = list(queue)
        queue.clear()
        return drained

    def read_spilled(self, artifact_ref: str) -> str | None:
        """Read spilled content from in-memory store or filesystem path."""
        if artifact_ref in self._spilled_artifacts:
            return self._spilled_artifacts[artifact_ref]
        path = Path(artifact_ref)
        if path.is_file():
            return path.read_text(encoding="utf-8")
        return None

    def history(self, *, team_id: str | None = None) -> list[AgentMessage]:
        """Return ordered message history, optionally filtered by team_id."""
        if team_id is None:
            return list(self._messages)
        return [msg for msg in self._messages if msg.team_id == team_id]


__all__ = ["MessageBus", "MessageRateLimitError"]
