"""list_skills tool returning policy-filtered skill summaries (name + description).

Callers: packages/tools/registry.py, agent_core, and unit tests.
Constraints: Filters against OrgPolicy when present; <= 280 LOC.
"""

from __future__ import annotations

from typing import ClassVar

from packages.contracts.org import OrgPolicy
from packages.contracts.tool import ToolResult, ToolSpec
from packages.skills.list_skills.schema import (
    TOOL_NAME,
    TOOL_READ_ONLY,
    TOOL_RISK,
    TOOL_TIMEOUT_S,
    ListSkillsArgs,
)
from packages.skills.loader import SkillLoader, SkillSummary
from packages.skills.matcher import SkillMatcher
from packages.skills.permissions import check_skill_permissions
from packages.tools.base import Tool, ToolContext


class ListSkillsTool(Tool):
    """Lists available skills filtered by OrgPolicy and optional query relevance."""

    args_schema: ClassVar[type[ListSkillsArgs]] = ListSkillsArgs

    def __init__(
        self,
        loader: SkillLoader | None = None,
        policy: OrgPolicy | None = None,
    ) -> None:
        self._loader = loader or SkillLoader()
        self._policy = policy
        self._matcher = SkillMatcher()

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec for list_skills."""
        return ToolSpec(
            name=TOOL_NAME,
            description=(
                "List available skills (name and short description) "
                "filtered by organization policy."
            ),
            json_schema=ListSkillsArgs.model_json_schema(),
            risk=TOOL_RISK,
            read_only=TOOL_READ_ONLY,
            timeout_s=TOOL_TIMEOUT_S,
        )

    async def run(self, args: ListSkillsArgs, ctx: ToolContext) -> ToolResult:
        """Return policy-allowed skill summaries, optionally ranked by query."""
        policy = self._policy
        raw_policy = ctx.extra.get("org_policy")
        if isinstance(raw_policy, OrgPolicy):
            policy = raw_policy

        allowed: list[SkillSummary] = []
        for entry in self._loader.registry.list_effective():
            if policy is not None:
                check = check_skill_permissions(
                    entry.manifest.permissions, policy, user_approved=True
                )
                if not check.allowed:
                    continue
            allowed.append(
                SkillSummary(
                    name=entry.manifest.name,
                    description=entry.manifest.description,
                    source=entry.source,
                    triggers=tuple(entry.manifest.triggers),
                )
            )

        if args.query:
            matched = self._matcher.rank(args.query, allowed, limit=10)
            items = [
                {
                    "name": m.summary.name,
                    "description": m.summary.description,
                    "source": m.summary.source.value,
                    "score": m.score,
                }
                for m in matched
            ]
        else:
            items = [
                {
                    "name": s.name,
                    "description": s.description,
                    "source": s.source.value,
                }
                for s in allowed
            ]
        return ToolResult(ok=True, output={"skills": items, "count": len(items)})


__all__ = ["ListSkillsTool"]
