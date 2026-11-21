"""read_skill tool loading SKILL.md or a bounded sub-file inside the skill root.

Callers: packages/tools/registry.py, agent_core, and unit tests.
Constraints: Strict path guard preventing escapes outside skill directory; <= 280 LOC.
"""

from __future__ import annotations

from typing import ClassVar

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.skills.loader import SkillLoader
from packages.skills.read_skill.schema import (
    TOOL_NAME,
    TOOL_READ_ONLY,
    TOOL_RISK,
    TOOL_TIMEOUT_S,
    ReadSkillArgs,
)
from packages.skills.usage_tracker import SkillUsageTracker
from packages.skills.validator import validate_skill_path
from packages.tools.base import Tool, ToolContext

MAX_READ_SKILL_BYTES = 65_536


class ReadSkillTool(Tool):
    """Loads full SKILL.md instructions or a specific file within a skill."""

    args_schema: ClassVar[type[ReadSkillArgs]] = ReadSkillArgs

    def __init__(
        self,
        loader: SkillLoader | None = None,
        tracker: SkillUsageTracker | None = None,
    ) -> None:
        self._loader = loader or SkillLoader()
        self._tracker = tracker or SkillUsageTracker()

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec for read_skill."""
        return ToolSpec(
            name=TOOL_NAME,
            description=(
                "Read full SKILL.md instructions or a relative file "
                "inside an installed skill."
            ),
            json_schema=ReadSkillArgs.model_json_schema(),
            risk=TOOL_RISK,
            read_only=TOOL_READ_ONLY,
            timeout_s=TOOL_TIMEOUT_S,
        )

    async def run(self, args: ReadSkillArgs, ctx: ToolContext) -> ToolResult:
        """Load SKILL.md body or a path-guarded file inside the skill directory."""
        entry = self._loader.registry.get(args.name)
        if entry is None:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.NOT_FOUND_FILE,
                    message=f"Skill '{args.name}' not found",
                ),
            )

        self._tracker.record(str(ctx.task_id), args.name)

        if args.file is None or args.file == "SKILL.md":
            content = entry.body[:MAX_READ_SKILL_BYTES]
            return ToolResult(
                ok=True,
                output={"name": args.name, "file": "SKILL.md", "content": content},
            )

        try:
            rel_posix = validate_skill_path(args.file)
        except AppError as exc:
            return ToolResult(
                ok=False,
                error=ToolError(code=exc.code, message=exc.message),
            )

        skill_dir = self._loader.get_skill_dir(args.name)
        if skill_dir is None:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.NOT_FOUND_FILE,
                    message="Skill has no disk directory",
                ),
            )

        resolved_root = skill_dir.resolve()
        target = (resolved_root / rel_posix).resolve()
        if not str(target).startswith(str(resolved_root) + "/") or not target.is_file():
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.PATH_TRAVERSAL,
                    message="Requested file is outside skill or missing",
                ),
            )

        raw = target.read_bytes()[:MAX_READ_SKILL_BYTES]
        return ToolResult(
            ok=True,
            output={
                "name": args.name,
                "file": rel_posix.as_posix(),
                "content": raw.decode("utf-8", errors="replace"),
            },
        )


__all__ = ["MAX_READ_SKILL_BYTES", "ReadSkillTool"]
