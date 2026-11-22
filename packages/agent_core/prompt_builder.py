"""Prompt template loader and variable substitution for agent_core/prompts/*.md.

Callers: context_builder, planner, reflector, verifier, and subagent runners.
Constraints: Zero unresolved {PLACEHOLDER} tokens; deterministic toolset sorting.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from datetime import date, datetime
from pathlib import Path
from typing import Final

from packages.agent_core.language import DEFAULT_LANGUAGE, resolve_response_language
from packages.agent_core.state import AgentRuntimeState
from packages.contracts.common import utc_now
from packages.contracts.task import TaskMode
from packages.contracts.tool import ToolSpec

PROMPTS_DIR: Final[Path] = Path(__file__).resolve().parent / "prompts"
DEFAULT_AGENT_NAME: Final[str] = "Manus"
UNRESOLVED_PLACEHOLDER_RE: Final[re.Pattern[str]] = re.compile(r"\{([A-Z][A-Z0-9_]*)\}")

KNOWN_PROMPT_NAMES: Final[frozenset[str]] = frozenset(
    {
        "system",
        "planner",
        "reflector",
        "compaction",
        "tool_guidelines",
        "safety",
        "finish_report",
        "verifier",
        "subagent_coder",
        "subagent_researcher",
        "subagent_reviewer",
    }
)


def _resolve_prompt_path(name: str, prompts_dir: Path | None = None) -> Path:
    base = (prompts_dir or PROMPTS_DIR).resolve()
    stem = name[:-3] if name.endswith(".md") else name
    if not stem or "/" in stem or "\\" in stem or ".." in stem:
        raise ValueError(f"Invalid prompt template name: {name!r}")
    target = (base / f"{stem}.md").resolve()
    if target.parent != base or not target.is_file():
        raise FileNotFoundError(f"Prompt template {name!r} not found in {base}")
    return target


def load_prompt_template(name: str, *, prompts_dir: Path | None = None) -> str:
    """Load raw markdown content for a named prompt in packages/agent_core/prompts."""
    return _resolve_prompt_path(name, prompts_dir).read_text(encoding="utf-8").strip()


def format_toolset_summary(
    tools: Sequence[ToolSpec | str] | Iterable[ToolSpec | str] | None = None,
) -> str:
    """Format tool names in deterministic sorted order for cache-stable prompts."""
    if tools is None:
        return "none"
    names = sorted(
        {
            (t.name if isinstance(t, ToolSpec) else str(t)).strip()
            for t in tools
            if (t.name if isinstance(t, ToolSpec) else str(t)).strip()
        }
    )
    return ", ".join(names) if names else "none"


def _format_date(value: date | datetime | str | None) -> str:
    if value is None:
        return utc_now().date().isoformat()
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    cleaned = value.strip()
    return cleaned if cleaned else utc_now().date().isoformat()


def find_unresolved_placeholders(text: str) -> list[str]:
    """Return any remaining uppercase {PLACEHOLDER} tokens found in text."""
    return sorted(set(UNRESOLVED_PLACEHOLDER_RE.findall(text)))


def render_template(
    template: str,
    variables: Mapping[str, str],
    *,
    strict: bool = True,
) -> str:
    """Substitute {KEY} placeholders in template and verify none remain."""
    rendered = template
    for key, val in variables.items():
        token = key if key.startswith("{") and key.endswith("}") else f"{{{key}}}"
        rendered = rendered.replace(token, str(val))
    if strict and (missing := find_unresolved_placeholders(rendered)):
        joined = ", ".join(f"{{{m}}}" for m in missing)
        raise ValueError(f"Unresolved prompt placeholders: {joined}")
    return rendered


def build_system_prompt(
    *,
    agent_name: str = DEFAULT_AGENT_NAME,
    current_date: date | datetime | str | None = None,
    mode: TaskMode | str = TaskMode.fast,
    response_language: str | None = None,
    state: AgentRuntimeState | None = None,
    user_text: str | None = None,
    tools: Sequence[ToolSpec | str] | None = None,
    include_tool_guidelines: bool = False,
    include_safety: bool = False,
    extra_variables: Mapping[str, str] | None = None,
    prompts_dir: Path | None = None,
) -> str:
    """Build the rendered primary system prompt with all runtime variables filled."""
    effective_mode = (
        state.mode.value
        if state is not None and mode == TaskMode.fast
        else (mode.value if isinstance(mode, TaskMode) else str(mode))
    )
    lang_src: AgentRuntimeState | str | None = user_text if user_text else state
    lang = resolve_response_language(
        lang_src, explicit_language=response_language, default=DEFAULT_LANGUAGE
    )
    variables: dict[str, str] = {
        "AGENT_NAME": agent_name.strip() or DEFAULT_AGENT_NAME,
        "CURRENT_DATE": _format_date(current_date),
        "TASK_MODE": effective_mode,
        "RESPONSE_LANGUAGE": lang,
        "TOOLSET": format_toolset_summary(tools),
    }
    if extra_variables:
        variables.update({str(k): str(v) for k, v in extra_variables.items()})

    sections = [
        render_template(
            load_prompt_template("system", prompts_dir=prompts_dir), variables
        )
    ]
    if include_tool_guidelines:
        sections.append(
            render_template(
                load_prompt_template("tool_guidelines", prompts_dir=prompts_dir),
                variables,
            )
        )
    if include_safety:
        sections.append(
            render_template(
                load_prompt_template("safety", prompts_dir=prompts_dir), variables
            )
        )
    return "\n\n".join(sections)


class PromptBuilder:
    """Loads and renders system, planner, reflector, compaction, and report prompts."""

    def __init__(
        self,
        *,
        agent_name: str = DEFAULT_AGENT_NAME,
        prompts_dir: Path | None = None,
    ) -> None:
        self.agent_name = agent_name
        self.prompts_dir = prompts_dir or PROMPTS_DIR

    def load(self, name: str) -> str:
        """Load raw prompt markdown by template name."""
        return load_prompt_template(name, prompts_dir=self.prompts_dir)

    def build_system(
        self,
        *,
        current_date: date | datetime | str | None = None,
        mode: TaskMode | str = TaskMode.fast,
        response_language: str | None = None,
        state: AgentRuntimeState | None = None,
        user_text: str | None = None,
        tools: Sequence[ToolSpec | str] | None = None,
        include_tool_guidelines: bool = False,
        include_safety: bool = False,
        extra_variables: Mapping[str, str] | None = None,
    ) -> str:
        """Render the main system prompt with all placeholders populated."""
        return build_system_prompt(
            agent_name=self.agent_name,
            current_date=current_date,
            mode=mode,
            response_language=response_language,
            state=state,
            user_text=user_text,
            tools=tools,
            include_tool_guidelines=include_tool_guidelines,
            include_safety=include_safety,
            extra_variables=extra_variables,
            prompts_dir=self.prompts_dir,
        )

    def build_planner(self) -> str:
        """Load the planner guidelines prompt."""
        return self.load("planner")

    def build_reflector(self) -> str:
        """Load the reflector error/loop analysis prompt."""
        return self.load("reflector")

    def build_compaction(self) -> str:
        """Load the context compaction must-keep prompt."""
        return self.load("compaction")

    def build_finish_report(self) -> str:
        """Load the finish report formatting prompt."""
        return self.load("finish_report")

    def build_extension_prompts(self, names: Sequence[str] = ()) -> str:
        """Load and join optional E7 guidance prompts (e.g. wide_research, takeover)."""
        parts = [self.load(n) for n in names if n]
        return "\n\n".join(parts)


__all__ = [
    "DEFAULT_AGENT_NAME",
    "KNOWN_PROMPT_NAMES",
    "PROMPTS_DIR",
    "UNRESOLVED_PLACEHOLDER_RE",
    "PromptBuilder",
    "build_system_prompt",
    "find_unresolved_placeholders",
    "format_toolset_summary",
    "load_prompt_template",
    "render_template",
]
