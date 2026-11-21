"""Platform execution limits, Cost Guard defaults, tool timeouts, and sandbox TTLs.

Callers: Config settings, tools executor, security, sandbox reaper, and agent_core.
Constraints: Pure constants and Pydantic LimitsConfig with zero upper-layer imports.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Any, Final, TypeAlias

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

MAX_TOOL_OUTPUT_BYTES: Final[int] = 20_480
TOOL_OUTPUT_PREVIEW_CHARS: Final[int] = 4_096

DEFAULT_TOOL_TIMEOUT_SECONDS: Final[int] = 60
SHELL_TOOL_TIMEOUT_SECONDS: Final[int] = 120
BROWSER_TOOL_TIMEOUT_SECONDS: Final[int] = 90
PYTHON_TOOL_TIMEOUT_SECONDS: Final[int] = 120
SEARCH_TOOL_TIMEOUT_SECONDS: Final[int] = 30

TOOL_TIMEOUT_SECONDS: Final[dict[str, int]] = {
    "shell_exec": SHELL_TOOL_TIMEOUT_SECONDS,
    "shell_view": 30,
    "shell_kill": 15,
    "shell_write_stdin": 30,
    "file_read": 30,
    "file_write": 30,
    "file_edit": 30,
    "file_search": 30,
    "file_list": 30,
    "web_search": SEARCH_TOOL_TIMEOUT_SECONDS,
    "web_fetch": 45,
    "browser_navigate": BROWSER_TOOL_TIMEOUT_SECONDS,
    "browser_view": 30,
    "browser_click": 45,
    "browser_type": 45,
    "browser_scroll": 30,
    "browser_key": 30,
    "browser_console": 30,
    "python_exec": PYTHON_TOOL_TIMEOUT_SECONDS,
    "expose_port": 30,
    "deploy_site": 180,
    "spawn_subagent": 600,
    "todo_update": 15,
    "ask_user": 30,
    "notify_user": 15,
    "finish": 60,
}

MAX_SUBAGENT_DEPTH: Final[int] = 2
MAX_SUBAGENT_PARALLEL: Final[int] = 4
MAX_READ_ONLY_PARALLEL_TOOLS: Final[int] = 4

SANDBOX_IDLE_TTL_SECONDS: Final[int] = 900
SANDBOX_HARD_TTL_SECONDS: Final[int] = 14_400
SANDBOX_WARM_POOL_MIN: Final[int] = 2
SANDBOX_WARM_POOL_MAX: Final[int] = 5

DEFAULT_TASK_BUDGET_USD: Final[Decimal] = Decimal("1.00")
DEFAULT_TASK_MAX_STEPS: Final[int] = 80
DEFAULT_TASK_MAX_SECONDS: Final[int] = 1800
BUDGET_WARNING_THRESHOLDS_PCT: Final[tuple[int, int]] = (80, 95)
CONTEXT_COMPACTION_THRESHOLD: Final[float] = 0.70

MAX_PROMPT_CHARS: Final[int] = 50_000
MAX_ATTACHMENTS_PER_TASK: Final[int] = 10
MAX_UPLOAD_FILE_BYTES: Final[int] = 50 * 1024 * 1024

MAX_MEMORY_ITEMS_PER_USER: Final[int] = 10_000
MAX_KNOWLEDGE_DOCS_PER_OWNER: Final[int] = 500
MAX_SCHEDULES_PER_OWNER: Final[int] = 50
MAX_WEBHOOK_ENDPOINTS_PER_OWNER: Final[int] = 20
MAX_MCP_SERVERS_PER_OWNER: Final[int] = 20
TAKEOVER_DEFAULT_TTL_SECONDS: Final[int] = 300
WIDE_RESEARCH_MAX_WORKERS: Final[int] = 10


def _reject_float_and_bool(value: Any) -> Any:
    """Reject float and bool inputs before Decimal validation."""
    if isinstance(value, bool | float):
        raise ValueError("USD budget must be Decimal, int, or decimal string")
    return value


BudgetUsd: TypeAlias = Annotated[
    Decimal,
    BeforeValidator(_reject_float_and_bool),
    Field(gt=Decimal(0), max_digits=12, decimal_places=6),
]


def get_tool_timeout_seconds(tool_name: str) -> int:
    """Return the configured default timeout in seconds for a named tool."""
    return TOOL_TIMEOUT_SECONDS.get(tool_name, DEFAULT_TOOL_TIMEOUT_SECONDS)


class LimitsConfig(BaseModel):
    """Validated runtime execution, Cost Guard, subagent, and sandbox TTL limits."""

    model_config = ConfigDict(frozen=True)

    max_tool_output_bytes: int = Field(default=MAX_TOOL_OUTPUT_BYTES, gt=0)
    tool_output_preview_chars: int = Field(default=TOOL_OUTPUT_PREVIEW_CHARS, gt=0)
    default_tool_timeout_seconds: int = Field(
        default=DEFAULT_TOOL_TIMEOUT_SECONDS, gt=0
    )
    max_subagent_depth: int = Field(default=MAX_SUBAGENT_DEPTH, ge=1, le=5)
    max_subagent_parallel: int = Field(default=MAX_SUBAGENT_PARALLEL, ge=1, le=16)
    max_read_only_parallel_tools: int = Field(
        default=MAX_READ_ONLY_PARALLEL_TOOLS, ge=1, le=16
    )
    sandbox_idle_ttl_seconds: int = Field(default=SANDBOX_IDLE_TTL_SECONDS, gt=0)
    sandbox_hard_ttl_seconds: int = Field(default=SANDBOX_HARD_TTL_SECONDS, gt=0)
    default_task_budget_usd: BudgetUsd = DEFAULT_TASK_BUDGET_USD
    default_task_max_steps: int = Field(default=DEFAULT_TASK_MAX_STEPS, gt=0)
    default_task_max_seconds: int = Field(default=DEFAULT_TASK_MAX_SECONDS, gt=0)
    context_compaction_threshold: float = Field(
        default=CONTEXT_COMPACTION_THRESHOLD, gt=0.0, lt=1.0
    )
    max_prompt_chars: int = Field(default=MAX_PROMPT_CHARS, gt=0)
    max_attachments_per_task: int = Field(default=MAX_ATTACHMENTS_PER_TASK, ge=1)
    max_upload_file_bytes: int = Field(default=MAX_UPLOAD_FILE_BYTES, gt=0)
    max_memory_items_per_user: int = Field(default=MAX_MEMORY_ITEMS_PER_USER, ge=1)
    max_knowledge_docs_per_owner: int = Field(
        default=MAX_KNOWLEDGE_DOCS_PER_OWNER, ge=1
    )
    max_schedules_per_owner: int = Field(default=MAX_SCHEDULES_PER_OWNER, ge=1)
    max_webhook_endpoints_per_owner: int = Field(
        default=MAX_WEBHOOK_ENDPOINTS_PER_OWNER, ge=1
    )
    max_mcp_servers_per_owner: int = Field(default=MAX_MCP_SERVERS_PER_OWNER, ge=1)
    takeover_default_ttl_seconds: int = Field(
        default=TAKEOVER_DEFAULT_TTL_SECONDS, gt=0
    )
    wide_research_max_workers: int = Field(
        default=WIDE_RESEARCH_MAX_WORKERS, ge=1, le=50
    )

    @model_validator(mode="after")
    def _validate_ttl_bounds(self) -> LimitsConfig:
        if self.sandbox_hard_ttl_seconds < self.sandbox_idle_ttl_seconds:
            raise ValueError(
                "sandbox_hard_ttl_seconds must be >= sandbox_idle_ttl_seconds"
            )
        return self


__all__ = [
    "BROWSER_TOOL_TIMEOUT_SECONDS",
    "BUDGET_WARNING_THRESHOLDS_PCT",
    "CONTEXT_COMPACTION_THRESHOLD",
    "DEFAULT_TASK_BUDGET_USD",
    "DEFAULT_TASK_MAX_SECONDS",
    "DEFAULT_TASK_MAX_STEPS",
    "DEFAULT_TOOL_TIMEOUT_SECONDS",
    "MAX_ATTACHMENTS_PER_TASK",
    "MAX_KNOWLEDGE_DOCS_PER_OWNER",
    "MAX_MCP_SERVERS_PER_OWNER",
    "MAX_MEMORY_ITEMS_PER_USER",
    "MAX_PROMPT_CHARS",
    "MAX_READ_ONLY_PARALLEL_TOOLS",
    "MAX_SCHEDULES_PER_OWNER",
    "MAX_SUBAGENT_DEPTH",
    "MAX_SUBAGENT_PARALLEL",
    "MAX_TOOL_OUTPUT_BYTES",
    "MAX_UPLOAD_FILE_BYTES",
    "MAX_WEBHOOK_ENDPOINTS_PER_OWNER",
    "PYTHON_TOOL_TIMEOUT_SECONDS",
    "SANDBOX_HARD_TTL_SECONDS",
    "SANDBOX_IDLE_TTL_SECONDS",
    "SANDBOX_WARM_POOL_MAX",
    "SANDBOX_WARM_POOL_MIN",
    "SEARCH_TOOL_TIMEOUT_SECONDS",
    "SHELL_TOOL_TIMEOUT_SECONDS",
    "TAKEOVER_DEFAULT_TTL_SECONDS",
    "TOOL_OUTPUT_PREVIEW_CHARS",
    "TOOL_TIMEOUT_SECONDS",
    "WIDE_RESEARCH_MAX_WORKERS",
    "LimitsConfig",
    "get_tool_timeout_seconds",
]
