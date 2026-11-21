"""video_compose tool: compose MP4 from clips/images, audio, and subtitles via ffmpeg.

Callers: ToolExecutor and agent_core dispatcher.
Constraints: Uses -preset veryfast, enforces timeout + process kill on expiry.
"""

from __future__ import annotations

import hashlib
import subprocess
from collections.abc import Callable
from pathlib import Path

from packages import observability as obs
from packages.contracts.common import new_file_id
from packages.contracts.errors import ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.events.tools import FileCreated
from packages.contracts.files import FileRef, validate_workspace_relative_path
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.security.path_guard import DEFAULT_WORKSPACE_ROOT, resolve_in_workspace
from packages.tools.base import Tool, ToolContext
from packages.tools.video_compose.schema import TOOL_SPEC, VideoComposeArgs

logger = obs.get_logger(__name__)
ProcessFactory = Callable[..., subprocess.Popen[bytes]]


class VideoComposeTool(Tool):
    """Compose MP4 video from clips, optional audio, and optional subtitles."""

    args_model = VideoComposeArgs
    args_schema = VideoComposeArgs

    def __init__(
        self,
        *,
        timeout_s: int = 120,
        popen_factory: ProcessFactory | None = None,
    ) -> None:
        self._timeout_s = timeout_s
        self._popen_factory = popen_factory

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for video_compose."""
        return TOOL_SPEC

    async def run(self, args: VideoComposeArgs, ctx: ToolContext) -> ToolResult:
        """Build ffmpeg command, execute with timeout, and emit file_created."""
        safe_rel = validate_workspace_relative_path(args.path)
        root: str | Path = ctx.workspace_path or DEFAULT_WORKSPACE_ROOT
        target = resolve_in_workspace(safe_rel, root)
        target.parent.mkdir(parents=True, exist_ok=True)

        cmd: list[str] = ["ffmpeg", "-y"]
        total_duration_s = 0.0
        for clip in args.spec.clips:
            clip_path = resolve_in_workspace(clip.path, root)
            if not clip_path.is_file():
                return ToolResult(
                    ok=False,
                    error=ToolError(
                        code=ErrorCode.NOT_FOUND_FILE,
                        message=f"Clip not found: {clip.path}",
                        retryable=False,
                    ),
                )
            total_duration_s += clip.duration_s
            if clip_path.suffix.lower() in {".png", ".jpg", ".jpeg"}:
                cmd.extend(["-loop", "1", "-t", str(clip.duration_s)])
            cmd.extend(["-i", str(clip_path)])

        if args.spec.audio:
            audio_path = resolve_in_workspace(args.spec.audio, root)
            if not audio_path.is_file():
                return ToolResult(
                    ok=False,
                    error=ToolError(
                        code=ErrorCode.NOT_FOUND_FILE,
                        message=f"Audio not found: {args.spec.audio}",
                        retryable=False,
                    ),
                )
            cmd.extend(["-i", str(audio_path)])

        if args.spec.subtitles:
            sub_path = resolve_in_workspace(args.spec.subtitles, root)
            cmd.extend(["-vf", f"subtitles={sub_path}"])

        cmd.extend(
            [
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-t",
                str(total_duration_s),
                str(target),
            ]
        )

        factory: ProcessFactory = self._popen_factory or subprocess.Popen
        try:
            proc = factory(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except OSError as exc:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.INTERNAL_ERROR,
                    message=f"Failed to launch ffmpeg: {exc}",
                    retryable=False,
                ),
            )

        try:
            _out, stderr = proc.communicate(timeout=self._timeout_s)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.TOOL_TIMEOUT,
                    message=f"ffmpeg timed out after {self._timeout_s}s",
                    retryable=True,
                ),
            )

        if proc.returncode != 0 or not target.is_file():
            err = stderr.decode("utf-8", errors="replace").strip()
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.INTERNAL_ERROR,
                    message=f"ffmpeg failed ({proc.returncode}): {err}",
                    retryable=False,
                ),
            )

        raw_bytes = target.read_bytes()
        sha256 = hashlib.sha256(raw_bytes).hexdigest()
        ref = FileRef(
            id=new_file_id(),
            task_id=ctx.resolved_task_id,
            path=safe_rel,
            mime="video/mp4",
            size=len(raw_bytes),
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
                "duration_s": round(total_duration_s, 3),
                "clip_count": len(args.spec.clips),
                "sha256": sha256,
            },
            artifacts=[ref],
        )
