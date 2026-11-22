"""Static linter for policy programs catching broad allows and conflicts."""

from __future__ import annotations

from fnmatch import fnmatchcase
from typing import Literal

from pydantic import BaseModel, ConfigDict

from packages.contracts.security_ext2 import PolicyAction
from packages.security.ext2.policy_lang.ast import PolicyProgram, PolicyRule


class LintFinding(BaseModel):
    """Single static-analysis finding on a PolicyProgram."""

    model_config = ConfigDict(frozen=True)

    severity: Literal["error", "warning"]
    code: str
    message: str
    rule_id: str | None = None
    line: int | None = None


def _is_unconditional_cover(earlier: PolicyRule, later: PolicyRule) -> bool:
    if earlier.condition is not None:
        return False
    return fnmatchcase(later.tool_pattern.lower(), earlier.tool_pattern.lower())


def lint_policy(program: PolicyProgram) -> list[LintFinding]:
    """Inspect a PolicyProgram for overly broad allows and dead/conflicting rules."""
    findings: list[LintFinding] = []

    if program.default_action == PolicyAction.allow:
        findings.append(
            LintFinding(
                severity="warning",
                code="PERMISSIVE_DEFAULT",
                message="Default action is 'allow'; prefer 'ask' or 'deny'.",
            )
        )

    for idx, rule in enumerate(program.rules):
        if (
            rule.action == PolicyAction.allow
            and rule.tool_pattern == "*"
            and rule.condition is None
        ):
            findings.append(
                LintFinding(
                    severity="error",
                    code="OVERLY_BROAD_ALLOW",
                    message=(
                        f"Rule '{rule.id}' unconditionally allows all tools "
                        "('allow tool *')."
                    ),
                    rule_id=rule.id,
                    line=rule.line,
                )
            )

        for prev in program.rules[:idx]:
            if _is_unconditional_cover(prev, rule):
                if (
                    prev.action != rule.action
                    and prev.tool_pattern == rule.tool_pattern
                ):
                    findings.append(
                        LintFinding(
                            severity="warning",
                            code="CONFLICTING_RULE",
                            message=(
                                f"Rule '{rule.id}' ({rule.action.value}) conflicts "
                                f"with earlier rule '{prev.id}' "
                                f"({prev.action.value})."
                            ),
                            rule_id=rule.id,
                            line=rule.line,
                        )
                    )
                else:
                    findings.append(
                        LintFinding(
                            severity="warning",
                            code="UNREACHABLE_RULE",
                            message=(
                                f"Rule '{rule.id}' is shadowed by earlier rule "
                                f"'{prev.id}'."
                            ),
                            rule_id=rule.id,
                            line=rule.line,
                        )
                    )
                break

    return findings
