"""Extended agent execution modes: research, code, data, browse, wide_research.

Callers: agent_core/modes.py, agent_core/runtime.py, agent_core/quality/rubrics.py.
Constraints: Maps each extended mode to its toolset, budget, and verifier flag.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import Final

from packages.contracts.task import TaskMode


class ExtendedMode(StrEnum):
    """Specialized task modes extending base fast/deep presets."""

    fast = "fast"
    deep = "deep"
    research = "research"
    code = "code"
    data = "data"
    browse = "browse"
    wide_research = "wide_research"


@dataclass(frozen=True, slots=True)
class ExtendedModeSpec:
    """Toolset, budget, and verifier policy for an ExtendedMode."""

    mode: ExtendedMode
    base_task_mode: TaskMode
    toolset: tuple[str, ...]
    max_steps: int
    max_usd: Decimal
    enable_verifier: bool
    max_concurrency: int = 1


EXTENDED_MODE_TABLE: Final[dict[ExtendedMode, ExtendedModeSpec]] = {
    ExtendedMode.fast: ExtendedModeSpec(
        mode=ExtendedMode.fast,
        base_task_mode=TaskMode.fast,
        toolset=("file_read", "file_write", "shell_exec", "web_search", "finish"),
        max_steps=40,
        max_usd=Decimal("0.50"),
        enable_verifier=False,
    ),
    ExtendedMode.deep: ExtendedModeSpec(
        mode=ExtendedMode.deep,
        base_task_mode=TaskMode.deep,
        toolset=(
            "file_read",
            "file_write",
            "file_edit",
            "shell_exec",
            "python_exec",
            "web_search",
            "web_fetch",
            "finish",
        ),
        max_steps=80,
        max_usd=Decimal("1.00"),
        enable_verifier=True,
    ),
    ExtendedMode.research: ExtendedModeSpec(
        mode=ExtendedMode.research,
        base_task_mode=TaskMode.deep,
        toolset=(
            "web_search",
            "web_fetch",
            "knowledge_search",
            "pdf_create",
            "docx_create",
            "finish",
        ),
        max_steps=60,
        max_usd=Decimal("1.50"),
        enable_verifier=True,
    ),
    ExtendedMode.code: ExtendedModeSpec(
        mode=ExtendedMode.code,
        base_task_mode=TaskMode.deep,
        toolset=(
            "file_read",
            "file_write",
            "file_edit",
            "file_search",
            "file_list",
            "shell_exec",
            "python_exec",
            "finish",
        ),
        max_steps=80,
        max_usd=Decimal("1.50"),
        enable_verifier=True,
    ),
    ExtendedMode.data: ExtendedModeSpec(
        mode=ExtendedMode.data,
        base_task_mode=TaskMode.deep,
        toolset=(
            "data_profile",
            "sql_query",
            "python_exec",
            "chart_create",
            "xlsx_create",
            "finish",
        ),
        max_steps=50,
        max_usd=Decimal("1.00"),
        enable_verifier=True,
    ),
    ExtendedMode.browse: ExtendedModeSpec(
        mode=ExtendedMode.browse,
        base_task_mode=TaskMode.deep,
        toolset=(
            "browser_navigate",
            "browser_view",
            "browser_click",
            "browser_type",
            "browser_scroll",
            "finish",
        ),
        max_steps=50,
        max_usd=Decimal("1.00"),
        enable_verifier=False,
    ),
    ExtendedMode.wide_research: ExtendedModeSpec(
        mode=ExtendedMode.wide_research,
        base_task_mode=TaskMode.deep,
        toolset=(
            "spawn_subagent",
            "web_search",
            "web_fetch",
            "xlsx_create",
            "pdf_create",
            "finish",
        ),
        max_steps=100,
        max_usd=Decimal("3.00"),
        enable_verifier=True,
        max_concurrency=5,
    ),
}


def get_extended_mode_spec(mode: ExtendedMode | str) -> ExtendedModeSpec:
    """Look up ExtendedModeSpec by enum or string name."""
    key = ExtendedMode(str(mode).strip().lower())
    return EXTENDED_MODE_TABLE[key]
