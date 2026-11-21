"""audio_transcribe tool: chunked server-side STT with continuous timestamps.

Callers: ToolExecutor and agent_core dispatcher.
Constraints: Splits large audio via chunker, calls SttProvider, merges timestamps.
"""

from __future__ import annotations

import mimetypes
from pathlib import Path
from typing import Final

from packages.contracts.errors import ErrorCode
from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.security.path_guard import DEFAULT_WORKSPACE_ROOT, resolve_in_workspace
from packages.tools.audio_transcribe.chunker import (
    merge_chunk_transcripts,
    split_audio_bytes,
)
from packages.tools.audio_transcribe.providers.base import (
    SttProvider,
    SttProviderError,
    TranscriptResult,
)
from packages.tools.audio_transcribe.schema import TOOL_SPEC, AudioTranscribeArgs
from packages.tools.base import Tool, ToolContext

DEFAULT_MAX_CHUNK_BYTES: Final[int] = 4 * 1024 * 1024


class AudioTranscribeTool(Tool):
    """Transcribe workspace audio files via a server-side SttProvider."""

    args_model = AudioTranscribeArgs
    args_schema = AudioTranscribeArgs

    def __init__(
        self,
        *,
        provider: SttProvider | None = None,
        max_chunk_bytes: int = DEFAULT_MAX_CHUNK_BYTES,
    ) -> None:
        self._provider = provider
        self._max_chunk_bytes = max_chunk_bytes

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for audio_transcribe."""
        return TOOL_SPEC

    async def run(self, args: AudioTranscribeArgs, ctx: ToolContext) -> ToolResult:
        """Read audio file, split into chunks if needed, transcribe, and merge."""
        safe_rel = validate_workspace_relative_path(args.path)
        root: str | Path = ctx.workspace_path or DEFAULT_WORKSPACE_ROOT
        target = resolve_in_workspace(safe_rel, root)

        if not target.is_file():
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.NOT_FOUND_FILE,
                    message=f"Audio file not found: {safe_rel}",
                    retryable=False,
                ),
            )

        provider = self._provider or ctx.extra.get("stt_provider")
        if provider is None:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.INTERNAL_ERROR,
                    message="No server-side SttProvider configured.",
                    retryable=False,
                ),
            )

        mime, _ = mimetypes.guess_type(str(target))
        mime = mime or "audio/wav"
        chunks = split_audio_bytes(
            target.read_bytes(), max_chunk_bytes=self._max_chunk_bytes
        )
        if not chunks:
            return ToolResult(
                ok=True,
                output={"path": safe_rel, "text": "", "segments": [], "chunk_count": 0},
            )

        chunk_results: list[tuple[object, TranscriptResult]] = []
        try:
            for chunk in chunks:
                res = await provider.transcribe(
                    chunk.data, mime=mime, lang=args.lang, diarize=args.diarize
                )
                chunk_results.append((chunk, res))
        except SttProviderError as exc:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.INTERNAL_ERROR,
                    message=str(exc),
                    retryable=exc.retryable,
                ),
            )

        merged = merge_chunk_transcripts(chunk_results)  # type: ignore[arg-type]
        return ToolResult(
            ok=True,
            output={
                "path": safe_rel,
                "text": merged.text,
                "language": merged.language,
                "chunk_count": len(chunks),
                "segments": [
                    {
                        "start_s": s.start_s,
                        "end_s": s.end_s,
                        "text": s.text,
                        "speaker": s.speaker,
                    }
                    for s in merged.segments
                ],
            },
        )
