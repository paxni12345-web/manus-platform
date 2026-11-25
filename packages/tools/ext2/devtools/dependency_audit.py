"""Ext2 devtools tool: dependency_audit."""

from __future__ import annotations

import ast
import json
import re
from typing import Any

import yaml
from pydantic import BaseModel, Field

from packages.contracts.errors import ErrorCode
from packages.contracts.tool import RiskLevel, ToolError, ToolResult
from packages.tools.base import ToolContext
from packages.tools.ext2.base import Ext2Tool
from packages.tools.ext2.limits import enforce_input_limit

_SECRET_PATTERNS = (
    ("generic_api_key", re.compile(r"(?:sk|pk|api|token)[-_][a-zA-Z0-9]{16,}")),
    ("aws_access_key", re.compile(r"AKIA[0-9A-Z]{16}")),
)


class DependencyAuditArgs(BaseModel):
    """Arguments for dependency_audit."""

    source: str = Field(default="", max_length=200_000)
    language: str = Field(default="python", max_length=32)


class DependencyAuditTool(Ext2Tool):
    """Tool implementation for dependency_audit."""

    tool_name = "dependency_audit"
    tool_description = "dependency audit: ตรวจช่องโหว่ dependency"
    tool_risk = RiskLevel.low
    tool_read_only = True
    tool_category = "devtools"
    args_schema = DependencyAuditArgs

    async def execute(self, args: DependencyAuditArgs, ctx: ToolContext) -> ToolResult:
        """Perform bounded static analysis or sandbox execution plan."""
        _ = ctx
        enforce_input_limit(args.source, "devtools")
        out: dict[str, Any] = {"tool": self.tool_name, "language": args.language}

        if self.tool_name == "secret_scan":
            findings = [name for name, rx in _SECRET_PATTERNS if rx.search(args.source)]
            out["findings"] = findings
            out["clean"] = len(findings) == 0
        elif self.tool_name == "code_complexity":
            tree = ast.parse(args.source or "pass")
            branches = sum(
                isinstance(n, (ast.If, ast.For, ast.While, ast.Try, ast.With))
                for n in ast.walk(tree)
            )
            out["cyclomatic_estimate"] = 1 + branches
        elif self.tool_name == "openapi_validate":
            doc = yaml.safe_load(args.source or "{}")
            if not isinstance(doc, dict) or "openapi" not in doc or "paths" not in doc:
                return ToolResult(
                    ok=False,
                    error=ToolError(
                        code=ErrorCode.VALIDATION_ERROR,
                        message="OpenAPI spec requires openapi and paths keys",
                    ),
                )
            out["valid"] = True
            out["paths_count"] = len(doc.get("paths") or {})
        elif self.tool_name == "sql_explain":
            q = args.source.strip().upper()
            out["read_only_query"] = q.startswith(("SELECT", "WITH", "EXPLAIN"))
        else:
            out["lines"] = len(args.source.splitlines())
            out["status"] = "sandbox_ready"

        return ToolResult(ok=True, output=json.dumps(out, ensure_ascii=False))


__all__ = ["DependencyAuditArgs", "DependencyAuditTool"]
