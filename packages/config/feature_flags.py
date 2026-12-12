"""Environment and DB-overridable feature flags controlling optional tool visibility.

Callers: Config settings, tools catalog/registry, and agent_core mode policies.
Constraints: Disabled flags must hide gated tools from exposed toolsets.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable, Mapping
from typing import Final, Protocol, TypeVar

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.task import TaskMode

BROWSER_TOOL_NAMES: Final[frozenset[str]] = frozenset(
    {
        "browser_navigate",
        "browser_view",
        "browser_click",
        "browser_type",
        "browser_scroll",
        "browser_key",
        "browser_console",
    }
)

_EXT_TOOL_GROUPS: Final[tuple[tuple[str, str], ...]] = (
    (
        "ext_docgen",
        "docx_create xlsx_create pdf_create pptx_create "
        "chart_create data_profile file_convert sql_query",
    ),
    ("ext_memory", "memory_save memory_search memory_forget"),
    ("ext_knowledge", "knowledge_search"),
    ("ext_scheduler", "schedule_create schedule_list schedule_cancel"),
    ("ext_connectors", "email_send"),
    ("ext_takeover", "request_takeover"),
    (
        "ext_media",
        "image_generate image_edit ocr_extract "
        "audio_transcribe tts_speak video_compose",
    ),
    (
        "ext2_browser",
        "browser_download_wait browser_drag browser_hover browser_screenshot_full "
        "browser_select_option browser_tabs browser_upload_file",
    ),
)

TOOL_FEATURE_FLAGS: Final[dict[str, str]] = {
    "spawn_subagent": "subagents",
    "deploy_site": "deploy_site",
    **dict.fromkeys(BROWSER_TOOL_NAMES, "browser"),
    **{name: flag for flag, names in _EXT_TOOL_GROUPS for name in names.split()},
}

_BUILTIN_FLAGS: Final[frozenset[str]] = frozenset(
    {
        "subagents",
        "browser",
        "deploy_site",
        "ext_connectors",
        "ext_mcp",
        "ext_memory",
        "ext_knowledge",
        "ext_scheduler",
        "ext_triggers",
        "ext_skills",
        "ext_docgen",
        "ext_media",
        "ext_wide_research",
        "ext_templates",
        "ext_takeover",
        "ext_notifications",
        "ext_pdpa",
        "ext_orgs",
        "ext_sso",
        "ext_billing",
        "ext_sandbox_prod",
        "ext_admin",
        "ext_mobile",
        "ext_sdks",
        "ext2_verify",
        "ext2_security_taint",
        "ext2_policy_lang",
        "ext2_costplan",
        "ext2_context",
        "ext2_browser",
        "ext2_spec_connectors",
        "ext2_llm_cascade",
        "ext2_channels",
        "ext2_thai",
        "ext2_line_ext",
        "ext2_templates",
        "ext2_skills_lib",
        "ext2_tools_ext2",
        "ext2_sandbox_ext2",
        "ext2_multi_agent",
        "ext2_learning",
        "ext2_realtime",
        "ext2_enterprise",
        "ext2_dlp",
        "ext2_legal_hold",
        "ext2_byok",
        "ext2_siem",
        "ext2_marketplace",
        "ext2_partners",
        "ext2_sdks",
        "ext2_gui_agent",
        "ext2_mlops",
    }
)
_TRUE_VALUES: Final[frozenset[str]] = frozenset({"1", "true", "yes", "on"})
_FALSE_VALUES: Final[frozenset[str]] = frozenset({"0", "false", "no", "off"})


class NamedTool(Protocol):
    """Structural protocol for Tool/ToolSpec objects exposing a name attribute."""

    @property
    def name(self) -> str:
        """Unique registered tool name."""


ToolT = TypeVar("ToolT", bound=NamedTool)


def _parse_bool_env(name: str, raw: str) -> bool:
    """Parse boolean environment strings strictly."""
    normalized = raw.strip().lower()
    if normalized in _TRUE_VALUES:
        return True
    if normalized in _FALSE_VALUES:
        return False
    raise ValueError(f"Invalid boolean value for {name}: {raw!r}")


class FeatureFlags(BaseModel):
    """Feature flags loaded from env with optional DB/per-tenant overrides."""

    model_config = ConfigDict(frozen=True)

    subagents: bool = True
    browser: bool = True
    deploy_site: bool = False
    ext_connectors: bool = False
    ext_mcp: bool = False
    ext_memory: bool = False
    ext_knowledge: bool = False
    ext_scheduler: bool = False
    ext_triggers: bool = False
    ext_skills: bool = False
    ext_docgen: bool = False
    ext_media: bool = False
    ext_wide_research: bool = False
    ext_templates: bool = False
    ext_takeover: bool = False
    ext_notifications: bool = False
    ext_pdpa: bool = False
    ext_orgs: bool = False
    ext_sso: bool = False
    ext_billing: bool = False
    ext_sandbox_prod: bool = False
    ext_admin: bool = False
    ext_mobile: bool = False
    ext_sdks: bool = False
    ext2_verify: bool = False
    ext2_security_taint: bool = False
    ext2_policy_lang: bool = False
    ext2_costplan: bool = False
    ext2_context: bool = False
    ext2_browser: bool = False
    ext2_spec_connectors: bool = False
    ext2_llm_cascade: bool = False
    ext2_channels: bool = False
    ext2_thai: bool = False
    ext2_line_ext: bool = False
    ext2_templates: bool = False
    ext2_skills_lib: bool = False
    ext2_tools_ext2: bool = False
    ext2_sandbox_ext2: bool = False
    ext2_multi_agent: bool = False
    ext2_learning: bool = False
    ext2_realtime: bool = False
    ext2_enterprise: bool = False
    ext2_dlp: bool = False
    ext2_legal_hold: bool = False
    ext2_byok: bool = False
    ext2_siem: bool = False
    ext2_marketplace: bool = False
    ext2_partners: bool = False
    ext2_sdks: bool = False
    ext2_gui_agent: bool = False
    ext2_mlops: bool = False
    overrides: dict[str, bool] = Field(default_factory=dict)

    def is_enabled(self, flag_name: str, *, mode: TaskMode | None = None) -> bool:
        """Return True if flag_name is enabled under the optional TaskMode."""
        if flag_name in self.overrides:
            enabled = self.overrides[flag_name]
        elif flag_name in _BUILTIN_FLAGS:
            enabled = bool(getattr(self, flag_name))
        else:
            enabled = False

        if flag_name == "subagents" and mode == TaskMode.fast:
            return False
        return enabled

    def is_tool_enabled(self, tool_name: str, *, mode: TaskMode | None = None) -> bool:
        """Return True if tool_name is allowed by feature flags and optional mode."""
        flag_name = TOOL_FEATURE_FLAGS.get(tool_name)
        if flag_name is None:
            return True
        return self.is_enabled(flag_name, mode=mode)

    def filter_tool_names(
        self,
        tool_names: Iterable[str],
        *,
        mode: TaskMode | None = None,
    ) -> list[str]:
        """Return only tool names whose gating feature flags are enabled."""
        return [name for name in tool_names if self.is_tool_enabled(name, mode=mode)]

    def filter_tools(
        self,
        tools: Iterable[ToolT],
        *,
        name_getter: Callable[[ToolT], str] | None = None,
        mode: TaskMode | None = None,
    ) -> list[ToolT]:
        """Filter Tool/ToolSpec objects, hiding any tool gated by a disabled flag."""
        resolve_name = name_getter if name_getter is not None else lambda t: t.name
        return [
            tool
            for tool in tools
            if self.is_tool_enabled(resolve_name(tool), mode=mode)
        ]

    def with_overrides(self, db_overrides: Mapping[str, bool]) -> FeatureFlags:
        """Return a copy of FeatureFlags merged with DB or tenant overrides."""
        updates: dict[str, object] = {}
        extra_overrides = dict(self.overrides)
        for key, value in db_overrides.items():
            if key in _BUILTIN_FLAGS:
                updates[key] = value
            else:
                extra_overrides[key] = value
        updates["overrides"] = extra_overrides
        return self.model_copy(update=updates)

    @classmethod
    def from_env(
        cls,
        environ: Mapping[str, str] | None = None,
        *,
        db_overrides: Mapping[str, bool] | None = None,
    ) -> FeatureFlags:
        """Build FeatureFlags from FEATURE_* env vars plus optional DB overrides."""
        env = os.environ if environ is None else environ
        env_map = {
            "subagents": "FEATURE_SUBAGENTS_ENABLED",
            "browser": "FEATURE_BROWSER_ENABLED",
            "deploy_site": "FEATURE_DEPLOY_SITE_ENABLED",
            **{
                flag: f"FEATURE_{flag.upper()}_ENABLED"
                for flag in _BUILTIN_FLAGS
                if flag.startswith(("ext_", "ext2_"))
            },
        }
        kwargs: dict[str, bool] = {}
        for field_name, env_key in env_map.items():
            raw = env.get(env_key)
            if raw is not None and raw.strip():
                kwargs[field_name] = _parse_bool_env(env_key, raw)

        flags = cls.model_validate(kwargs)
        if db_overrides:
            return flags.with_overrides(db_overrides)
        return flags


__all__ = [
    "BROWSER_TOOL_NAMES",
    "TOOL_FEATURE_FLAGS",
    "FeatureFlags",
    "NamedTool",
]
