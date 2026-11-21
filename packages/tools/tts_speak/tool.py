"""tts_speak tool: chunked server-side TTS synthesis saving audio artifacts.

Callers: ToolExecutor and agent_core dispatcher.
Constraints: Splits long text into <= max_chunk_chars pieces and concatenates audio.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Final

from packages import observability as obs
from packages.contracts.common import new_file_id
from packages.contracts.errors import ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.events.tools import FileCreated
from packages.contracts.files import FileRef, validate_workspace_relative_path
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.security.path_guard import DEFAULT_WORKSPACE_ROOT, resolve_in_workspace
from packages.tools.base import Tool, ToolContext
from packages.tools.tts_speak.providers.base import TtsProvider, TtsProviderError
from packages.tools.tts_speak.schema import TOOL_SPEC, TtsSpeakArgs

logger = obs.get_logger(__name__)
DEFAULT_MAX_CHUNK_CHARS: Final[int] = 1000


def split_tts_text(text: str, max_chars: int = DEFAULT_MAX_CHUNK_CHARS) -> list[str]:
    """Split text into chunks <= max_chars on whitespace/sentence boundaries."""
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]
    chunks: list[str] = []
    remaining = cleaned
    while len(remaining) > max_chars:
        split_at = remaining.rfind(" ", 0, max_chars)
        if split_at <= 0:
            split_at = max_chars
        chunks.append(remaining[:split_at].strip())
        remaining = remaining[split_at:].strip()
    if remaining:
        chunks.append(remaining)
    return chunks


class TtsSpeakTool(Tool):
    """Synthesize speech from text via a server-side TtsProvider."""

    args_model = TtsSpeakArgs
    args_schema = TtsSpeakArgs

    def __init__(
        self,
        *,
        provider: TtsProvider | None = None,
        max_chunk_chars: int = DEFAULT_MAX_CHUNK_CHARS,
    ) -> None:
        self._provider = provider
        self._max_chunk_chars = max_chunk_chars

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for tts_speak."""
        return TOOL_SPEC

    async def run(self, args: TtsSpeakArgs, ctx: ToolContext) -> ToolResult:
        """Chunk text, synthesize via TtsProvider, write file, and emit file_created."""
        provider = self._provider or ctx.extra.get("tts_provider")
        if provider is None:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.INTERNAL_ERROR,
                    message="No server-side TtsProvider configured.",
                    retryable=False,
                ),
            )

        chunks = split_tts_text(args.text, max_chars=self._max_chunk_chars)
        audio_parts: list[bytes] = []
        mime = "audio/mpeg"
        try:
            for chunk in chunks:
                res = await provider.synthesize(chunk, voice=args.voice, lang=args.lang)
                audio_parts.append(res.data)
                mime = res.mime
        except TtsProviderError as exc:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.INTERNAL_ERROR,
                    message=str(exc),
                    retryable=exc.retryable,
                ),
            )

        combined = b"".join(audio_parts)
        safe_rel = validate_workspace_relative_path(args.path)
        root: str | Path = ctx.workspace_path or DEFAULT_WORKSPACE_ROOT
        target = resolve_in_workspace(safe_rel, root)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(combined)

        sha256 = hashlib.sha256(combined).hexdigest()
        ref = FileRef(
            id=new_file_id(),
            task_id=ctx.resolved_task_id,
            path=safe_rel,
            mime=mime,
            size=len(combined),
            storage_key=f"tasks/{ctx.resolved_task_id}/files/{safe_rel}",
            sha256=sha256,
        )
        if ctx.event_emitter is not None:
            payload = FileCreated(file_ref=ref).model_dump(mode="json")
            try:
                await ctx.event_emitter.emit(
                    ctx.resolved_task_id, EventType.file_created, payload
                )
            except Exception as exc:
                logger.warning("Failed emitting file_created event: %s", exc)

        return ToolResult(
            ok=True,
            output={
                "path": safe_rel,
                "chunk_count": len(chunks),
                "bytes_written": len(combined),
                "sha256": sha256,
            },
            artifacts=[ref],
        )
