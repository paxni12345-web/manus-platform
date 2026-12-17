"""Isolated sandbox tool-server runtime configuration parsed from environment.

Callers: Toolserver app, auth middleware, routers, and workspace services.
Constraints: ADR-003 strictly forbids importing packages.db or packages.config.secrets.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from packages.contracts.sandbox import ResourceLimits


class ToolServerConfig(BaseSettings):
    """Environment configuration for the in-sandbox tool-server daemon."""

    model_config = SettingsConfigDict(
        env_prefix="SANDBOX_",
        case_sensitive=False,
        extra="ignore",
    )

    auth_token: str = ""
    sandbox_id: str = Field(
        default="", validation_alias=AliasChoices("SANDBOX_ID", "sandbox_id")
    )
    auth_header: str = Field(default="Authorization", min_length=1)
    workspace_root: Path = Path("/workspace")
    host: str = Field(default="127.0.0.1", min_length=1)
    port: int = Field(default=8080, ge=1, le=65535)
    max_pty_sessions: int = Field(default=8, ge=1, le=64)
    max_background_processes: int = Field(default=16, ge=1, le=128)
    max_output_bytes: int = Field(default=1_048_576, ge=4096)
    max_file_read_bytes: int = Field(default=2_097_152, ge=4096)
    default_timeout_s: int = Field(
        default_factory=lambda: ResourceLimits().cmd_timeout_s,
        ge=1,
        le=600,
    )
    browser_max_tabs: int = Field(default=5, ge=1, le=20)
    browser_user_agent: str = (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )

    @field_validator("workspace_root")
    @classmethod
    def _normalize_workspace_root(cls, value: Path) -> Path:
        raw = str(value).strip()
        if not raw:
            raise ValueError("workspace_root must not be empty")
        return Path(raw).resolve(strict=False)


def load_toolserver_config() -> ToolServerConfig:
    """Instantiate ToolServerConfig from current process environment variables."""
    return ToolServerConfig()


__all__ = ["ToolServerConfig", "load_toolserver_config"]
