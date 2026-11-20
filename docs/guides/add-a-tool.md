# Guide: Adding a New Tool

Every agent capability lives under `packages/tools/<tool_name>/` as a modular, strongly typed package paired with unit tests and prompt documentation.

---

## 1. Architectural Rules & Invariants

Before writing code, verify these repository constraints enforced by `.importlinter` and `scripts/check_manifest.py`:

1. **Strict Layering (ADR-002)**: `packages/tools` **must never** import `packages/agent_core` or `apps/*`. Use Dependency-Inversion Protocol ports defined in `packages/contracts/tool.py`:
   - `EventEmitterPort`
   - `PlanPort`
   - `SubagentPort`
   - `FinishPort`
2. **Manifest Registration**: Every new file must be declared in `docs/plan/manifest.json` (and `docs/plan/MANIFEST.md`). Never leave un-manifested files on disk.
3. **File Size**: Keep every source and test file under **300 LOC** (`scripts/loc_report.py`).
4. **Security Boundaries**:
   - File paths must be workspace-relative under `/workspace` and validated via `validate_workspace_relative_path` (`packages/contracts/files.py`) and `packages/security/path_guard.py`.
   - Network URLs must pass `packages/security/ssrf_guard.py`.
   - **Admin-only configs (`SEARXNG_URL`, DB DSNs, API secrets) must NEVER appear in tool argument schemas**, tool outputs, or sandbox environment variables.
   - Wrap untrusted external content (HTML, search snippets, downloaded documents) using `packages/security/untrusted_wrapper.py` (`<tool_result untrusted="true">...</tool_result>`).
   - Truncate/offload outputs exceeding `MAX_TOOL_OUTPUT_BYTES` (`20480` bytes) via `packages/tools/output_truncation.py`.

---

## 2. Step-by-Step Implementation

Suppose we are adding a tool named `csv_profile`.

### Step 1: Register Files in the Manifest

Ensure entries exist in `docs/plan/manifest.json` (layer `tools`, module `tools`) for:
- `packages/tools/csv_profile/__init__.py`
- `packages/tools/csv_profile/schema.py`
- `packages/tools/csv_profile/tool.py`
- `tests/unit/tools/csv_profile/test_tool.py`

### Step 2: Define the Input Schema (`schema.py`)

Use Pydantic v2 `BaseModel` with `extra="forbid"`, clear `Field(description=...)` strings for LLM schema generation, and explicit risk/timeout constants:

```python
"""Input schema and risk metadata for the csv_profile tool.

Callers: packages/tools/csv_profile/tool.py, packages/tools/catalog.py.
Constraints: Rejects extra fields and non-workspace relative paths.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.files import validate_workspace_relative_path
from packages.contracts.tool import RiskLevel

TOOL_NAME = "csv_profile"
TOOL_RISK = RiskLevel.low
TOOL_READ_ONLY = True
TOOL_TIMEOUT_S = 30


class CsvProfileArgs(BaseModel):
    """Arguments accepted by csv_profile."""

    model_config = ConfigDict(extra="forbid")

    path: str = Field(description="Workspace-relative POSIX path to a CSV file.")
    max_rows: int = Field(default=1000, ge=1, le=50_000)

    @field_validator("path")
    @classmethod
    def _validate_path(cls, value: str) -> str:
        return validate_workspace_relative_path(value)


def build_tool_spec() -> ToolSpec:
    """Build the canonical ToolSpec for csv_profile."""
    return ToolSpec(
        name=TOOL_NAME,
        description="Compute summary statistics for a CSV file in /workspace.",
        json_schema=CsvProfileArgs.model_json_schema(),
        risk=TOOL_RISK,
        timeout_s=TOOL_TIMEOUT_S,
        read_only=TOOL_READ_ONLY,
    )


TOOL_SPEC = build_tool_spec()
```

- Set `read_only = True` **only** when the tool performs no mutations (allowing `packages/agent_core/parallel_executor.py` to batch read-only calls safely).
- Classify `RiskLevel`:
  - `low`: read-only or safe non-destructive workspace queries.
  - `medium`: workspace writes, PTY commands, browser mutations, port exposure.
  - `high`: external side effects (e.g., `deploy_site`), gated by `packages/agent_core/approval_gate.py`.
- Add the default timeout to `TOOL_TIMEOUT_SECONDS` in `packages/config/limits.py` if different from `DEFAULT_TOOL_TIMEOUT_SECONDS` (`60s`).

### Step 3: Implement the Tool (`tool.py` & `__init__.py`)

Subclass `Tool` from `packages/tools/base.py`:

```python
"""Profile a workspace CSV file inside the isolated sandbox.

Callers: ToolExecutor via ToolRegistry.
Constraints: Runs inside sandbox via ToolContext.sandbox; never accesses host FS.
"""

from __future__ import annotations

from packages.contracts.errors import ErrorCode
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.csv_profile.schema import (
    TOOL_NAME,
    TOOL_READ_ONLY,
    TOOL_RISK,
    TOOL_TIMEOUT_S,
    CsvProfileArgs,
)


class CsvProfileTool(Tool[CsvProfileArgs]):
    """Inspect column types, row counts, and null rates for a workspace CSV."""

    name = TOOL_NAME
    args_model = CsvProfileArgs

    def spec(self) -> ToolSpec:
        return ToolSpec(
            name=self.name,
            description="Compute summary statistics for a CSV file in /workspace.",
            json_schema=CsvProfileArgs.model_json_schema(),
            risk=TOOL_RISK,
            timeout_s=TOOL_TIMEOUT_S,
            read_only=TOOL_READ_ONLY,
        )

    async def run(self, args: CsvProfileArgs, ctx: ToolContext) -> ToolResult:
        # Delegate execution to sandbox via ctx.sandbox (SandboxBinding), never host OS.
        res = await ctx.sandbox.read_file_stats(args.path, max_rows=args.max_rows)
        if not res.ok:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.VALIDATION_ERROR,
                    message=res.error_message,
                    hint="Verify the CSV path exists under /workspace.",
                    retryable=False,
                ),
            )
        return ToolResult(ok=True, output=res.summary)
```

Export the tool class and factory in `packages/tools/csv_profile/__init__.py`.

> [!NOTE]
> `ToolResult(ok=False)` **must** always include a `ToolError` (enforced by Pydantic validator in `packages/contracts/tool.py`). Provide an actionable `hint` so the LLM reflector (`packages/agent_core/reflector.py`) can recover instead of repeating the failing call.

### Step 4: Register in Catalog, Permissions & Feature Flags

1. **`packages/tools/catalog.py`**: Register the new tool in `build_toolset(mode, role, flags)`.
2. **`packages/tools/permissions.py`**: Ensure `TaskMode` (`fast` vs `deep`) and subagent roles (`packages/agent_core/subagent_roles.py`) explicitly include or exclude the tool as appropriate (for example, `researcher` subagents only receive read-only/search/note tools).
3. **`packages/config/feature_flags.py`**: If the tool must be toggled by environment/tenant flags (like `browser` or `deploy_site`), add it to `TOOL_FEATURE_FLAGS`.

### Step 5: Document Usage in Prompt Guidelines

Add concise guidance in `packages/agent_core/prompts/tool_guidelines.md`:
- When the agent should choose this tool over `python_exec` or `file_read`.
- Expected constraints (path format, output limits, failure hints).

### Step 6: Write Unit Tests (`tests/unit/tools/<tool_name>/test_tool.py`)

Unit tests must run completely offline without Docker or network access:
- Use `FakeSandboxProvider` (`packages/sandbox/providers/fake.py`) or mocked `ToolContext`.
- Test schema validation (valid args, rejected extra fields, path traversal `../etc/passwd` or `/etc/passwd`).
- Test success path (`ok=True`), error path (`ok=False` with `ToolError`), and any security scrubbing or `<tool_result untrusted="true">` wrapping.

---

## 3. Verification Checklist

```bash
.venv/bin/ruff check packages/tools tests/unit/tools
.venv/bin/mypy --strict --namespace-packages --explicit-package-bases packages/tools
.venv/bin/lint-imports
.venv/bin/pytest tests/unit/tools/csv_profile/test_tool.py -v
.venv/bin/python scripts/check_manifest.py --allow-planned
.venv/bin/python scripts/loc_report.py --strict
```
