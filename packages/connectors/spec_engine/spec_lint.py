"""Static linter for spec-driven connector definitions and directories.

Callers: scripts/check_connectors.py, scripts/new_connector.py, CI tests.
Constraints: Detects over-broad scopes, missing risk/approval, duplicate paths/tools,
missing fixtures, and unsafe base URLs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from packages.connectors.spec_engine.request_builder import (
    UnsafeRequestError,
    validate_base_url,
)
from packages.connectors.spec_engine.risk_policy import (
    RiskPolicyError,
    classify_tool_risk,
    minimum_risk_for_tool,
)
from packages.connectors.spec_engine.schema import ConnectorSpecFile
from packages.contracts.tool import RiskLevel


@dataclass(frozen=True, slots=True)
class LintIssue:
    """Single lint error or warning."""

    severity: str
    code: str
    message: str


@dataclass(frozen=True, slots=True)
class LintResult:
    """Aggregated lint outcome for a connector spec."""

    connector_id: str
    errors: list[LintIssue] = field(default_factory=list)
    warnings: list[LintIssue] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """Return True if no errors were found."""
        return len(self.errors) == 0


def lint_spec(
    spec: ConnectorSpecFile,
    *,
    connector_dir: Path | None = None,
) -> LintResult:
    """Run static lint rules against a parsed ConnectorSpecFile and optional dir."""
    errors: list[LintIssue] = []
    warnings: list[LintIssue] = []

    if spec.mode == "http":
        try:
            validate_base_url(spec.base_url)
        except UnsafeRequestError as exc:
            errors.append(LintIssue("error", "UNSAFE_BASE_URL", str(exc)))

    if not spec.description.strip():
        warnings.append(
            LintIssue("warning", "MISSING_DESCRIPTION", "Spec description is empty")
        )

    if not spec.tools:
        errors.append(
            LintIssue("error", "NO_TOOLS", "Spec must define at least one tool")
        )

    seen_names: set[str] = set()
    seen_endpoints: set[tuple[str, str]] = set()
    used_scopes: set[str] = set()

    for tool in spec.tools:
        if tool.name in seen_names:
            errors.append(
                LintIssue(
                    "error",
                    "DUPLICATE_TOOL_NAME",
                    f"Duplicate tool name: {tool.name!r}",
                )
            )
        seen_names.add(tool.name)

        if tool.mode == "http":
            endpoint = (tool.method.upper(), tool.path)
            if endpoint in seen_endpoints:
                errors.append(
                    LintIssue(
                        "error",
                        "DUPLICATE_PATH",
                        f"Duplicate endpoint {endpoint[0]} {endpoint[1]}",
                    )
                )
            seen_endpoints.add(endpoint)

        used_scopes.update(tool.required_scopes)
        effective_method = "GET" if tool.mode == "db" else tool.method
        min_risk = minimum_risk_for_tool(
            effective_method, name=tool.name, path=tool.path
        )
        if min_risk != RiskLevel.low and tool.risk is None:
            warnings.append(
                LintIssue(
                    "warning",
                    "IMPLICIT_WRITE_RISK",
                    f"Write/high-risk tool {tool.name!r} should "
                    "explicitly declare risk",
                )
            )
        try:
            classify_tool_risk(
                effective_method,
                name=tool.name,
                path=tool.path,
                explicit_risk=tool.risk,
                requires_approval=tool.requires_approval,
            )
        except RiskPolicyError as exc:
            errors.append(LintIssue("error", "RISK_POLICY", str(exc)))

    declared_scopes = set(spec.auth.scopes)
    unused_scopes = declared_scopes - used_scopes
    if spec.auth.type != "none" and unused_scopes and spec.tools:
        warnings.append(
            LintIssue(
                "warning",
                "EXCESS_SCOPES",
                f"Auth scopes not referenced by any tool: {sorted(unused_scopes)}",
            )
        )

    if connector_dir is not None:
        fixture_file = connector_dir / "fixtures" / "recorded.json"
        if not fixture_file.is_file():
            errors.append(
                LintIssue(
                    "error",
                    "MISSING_FIXTURES",
                    f"Missing fixture file: {fixture_file}",
                )
            )

    return LintResult(connector_id=spec.id, errors=errors, warnings=warnings)


__all__ = ["LintIssue", "LintResult", "lint_spec"]
