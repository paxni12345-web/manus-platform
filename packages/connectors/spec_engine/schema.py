"""Pydantic v2 schema and YAML parser for declarative connector specs.

Callers: loader, spec_lint, SpecConnector, scripts/new_connector.py.
Constraints: Validates spec_version, auth, pagination, rate_limit, errors, tools.
"""

from __future__ import annotations

from typing import Any, Final, Literal

import yaml
from pydantic import BaseModel, Field, ValidationError, model_validator

from packages.connectors.spec_engine.risk_policy import (
    RiskPolicyError,
    classify_tool_risk,
)

SUPPORTED_SPEC_VERSIONS: Final[frozenset[str]] = frozenset({"1", "1.0"})


class SpecValidationError(ValueError):
    """Raised when a connector spec YAML fails syntax or schema validation."""

    def __init__(
        self,
        message: str,
        *,
        line: int | None = None,
        field: str | None = None,
    ) -> None:
        self.line = line
        self.field = field
        parts: list[str] = []
        if line is not None:
            parts.append(f"line {line}")
        if field:
            parts.append(f"field '{field}'")
        prefix = f"[{', '.join(parts)}] " if parts else ""
        super().__init__(f"{prefix}{message}")


class SpecAuthConfig(BaseModel):
    """Authentication configuration for a spec-driven connector."""

    type: Literal["oauth2", "api_key", "bot_token", "none"] = "none"
    authorize_url: str | None = None
    token_url: str | None = None
    pkce: bool = True
    scopes: list[str] = Field(default_factory=list)
    placement: Literal["header", "query", "basic"] = "header"
    header_name: str = "Authorization"
    query_param: str = "api_key"
    prefix: str = "Bearer"


class SpecRateLimitConfig(BaseModel):
    """Rate-limit policy for a connector."""

    requests_per_second: float = Field(default=5.0, gt=0)
    burst: int = Field(default=10, ge=1)
    retry_after_header: str = "Retry-After"


class SpecPaginationConfig(BaseModel):
    """Pagination strategy and hard bounds."""

    strategy: Literal[
        "none", "cursor", "page", "offset", "link_header", "next_token"
    ] = "none"
    param_name: str = "cursor"
    limit_param: str = "limit"
    cursor_path: str = "next_cursor"
    items_path: str = "items"
    max_pages: int = Field(default=10, ge=1, le=100)
    max_items: int = Field(default=200, ge=1, le=5000)
    page_size: int = Field(default=50, ge=1, le=500)


class SpecErrorMapping(BaseModel):
    """Provider-specific HTTP/body error mapping overrides."""

    status_codes: dict[int, str] = Field(default_factory=dict)
    error_field: str | None = None
    message_field: str | None = None


class SpecResponseConfig(BaseModel):
    """Response extraction and truncation rules."""

    extract: str | None = None
    fields: dict[str, str] = Field(default_factory=dict)
    max_chars: int = Field(default=16000, ge=100, le=200000)


class SpecDbConfig(BaseModel):
    """Server-side proxy database configuration for mode=db connectors."""

    engine: Literal["postgres", "mysql", "sqlite", "mssql"] = "postgres"
    proxy_url: str | None = None
    max_rows: int = Field(default=200, ge=1, le=5000)
    timeout_s: float = Field(default=10.0, gt=0, le=60.0)


class SpecWebhookConfig(BaseModel):
    """Inbound webhook signature verification and event mapping."""

    signature_header: str = "X-Signature-256"
    algorithm: Literal["hmac-sha256", "hmac-sha1", "slack-v0", "line-b64"] = (
        "hmac-sha256"
    )
    prefix: str = ""
    event_id_path: str = "event_id"
    event_type_path: str = "type"
    timestamp_header: str | None = None
    max_skew_seconds: int = Field(default=300, ge=1)
    events: list[str] = Field(default_factory=list)


class SpecHealthcheckConfig(BaseModel):
    """Healthcheck endpoint and scope check configuration."""

    method: Literal["GET", "HEAD", "POST"] = "GET"
    path: str = ""
    expected_status: list[int] = Field(default_factory=lambda: [200])
    required_scopes: list[str] = Field(default_factory=list)


class SpecDeprecationConfig(BaseModel):
    """Deprecation and sunset lifecycle flags."""

    deprecated: bool = False
    sunset_at: str | None = None
    replacement_id: str | None = None
    notice: str | None = None


class SpecToolDef(BaseModel):
    """Declarative tool definition inside a connector spec."""

    name: str = Field(min_length=1, max_length=128)
    description: str = Field(min_length=1)
    mode: Literal["http", "db"] = "http"
    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE"] = "GET"
    path: str = ""
    input_schema: dict[str, Any] = Field(
        default_factory=lambda: {"type": "object", "properties": {}}
    )
    query_params: dict[str, str] = Field(default_factory=dict)
    headers: dict[str, str] = Field(default_factory=dict)
    body_template: dict[str, Any] | None = None
    risk: Literal["low", "medium", "high"] | None = None
    requires_approval: bool | None = None
    required_scopes: list[str] = Field(default_factory=list)
    pagination: SpecPaginationConfig | None = None
    response: SpecResponseConfig | None = None
    sql_template: str | None = None
    db_max_rows: int = Field(default=100, ge=1, le=5000)
    db_timeout_s: float = Field(default=10.0, gt=0, le=60.0)

    @model_validator(mode="after")
    def _validate_risk_policy(self) -> SpecToolDef:
        effective_method = "GET" if self.mode == "db" else self.method
        try:
            classify_tool_risk(
                effective_method,
                name=self.name,
                path=self.path,
                explicit_risk=self.risk,
                requires_approval=self.requires_approval,
            )
        except RiskPolicyError as exc:
            raise ValueError(str(exc)) from exc
        return self


class ConnectorSpecFile(BaseModel):
    """Root model representing a complete connector spec.yaml file."""

    spec_version: str = "1.0"
    id: str = Field(min_length=1, max_length=64, pattern=r"^[a-z][a-z0-9_-]*$")
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    category: str = "general"
    mode: Literal["http", "db"] = "http"
    base_url: str = ""
    auth: SpecAuthConfig = Field(default_factory=SpecAuthConfig)
    rate_limit: SpecRateLimitConfig | None = None
    pagination: SpecPaginationConfig | None = None
    errors: SpecErrorMapping | None = None
    db: SpecDbConfig | None = None
    webhook: SpecWebhookConfig | None = None
    healthcheck: SpecHealthcheckConfig | None = None
    deprecation: SpecDeprecationConfig | None = None
    tools: list[SpecToolDef] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_version_and_mode(self) -> ConnectorSpecFile:
        if self.spec_version not in SUPPORTED_SPEC_VERSIONS:
            raise ValueError(
                f"Unsupported spec_version {self.spec_version!r}; "
                f"expected one of {sorted(SUPPORTED_SPEC_VERSIONS)}"
            )
        if self.mode == "http" and not self.base_url:
            raise ValueError("base_url is required when mode='http'")
        if self.mode == "db" and self.db is None:
            raise ValueError("db configuration is required when mode='db'")
        return self


def _find_field_line(raw_yaml: str, field_name: str) -> int | None:
    """Best-effort lookup of the 1-based line number for a YAML key."""
    if not field_name:
        return None
    target = f"{field_name}:"
    for idx, line in enumerate(raw_yaml.splitlines(), start=1):
        stripped = line.lstrip()
        if stripped.startswith(target) or stripped.startswith(f"- {target}"):
            return idx
    return None


def parse_spec_yaml(raw_yaml: str, *, source: str = "<string>") -> ConnectorSpecFile:
    """Parse and validate a YAML connector spec string with line/field context."""
    try:
        loaded = yaml.safe_load(raw_yaml)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        line = (mark.line + 1) if mark is not None else None
        raise SpecValidationError(
            f"Invalid YAML syntax in {source}: {exc}",
            line=line,
        ) from exc

    if not isinstance(loaded, dict):
        raise SpecValidationError(
            f"Spec root in {source} must be a YAML mapping",
            line=1,
        )

    try:
        return ConnectorSpecFile.model_validate(loaded)
    except ValidationError as exc:
        errors = exc.errors()
        first = errors[0] if errors else None
        loc = ".".join(str(part) for part in first["loc"]) if first else ""
        leaf = str(first["loc"][-1]) if first and first["loc"] else ""
        line = _find_field_line(raw_yaml, leaf)
        msg = str(first["msg"]) if first else str(exc)
        raise SpecValidationError(
            f"Spec validation failed in {source}: {msg}",
            line=line,
            field=loc or None,
        ) from exc


__all__ = [
    "SUPPORTED_SPEC_VERSIONS",
    "ConnectorSpecFile",
    "SpecAuthConfig",
    "SpecDbConfig",
    "SpecDeprecationConfig",
    "SpecErrorMapping",
    "SpecHealthcheckConfig",
    "SpecPaginationConfig",
    "SpecRateLimitConfig",
    "SpecResponseConfig",
    "SpecToolDef",
    "SpecValidationError",
    "SpecWebhookConfig",
    "parse_spec_yaml",
]
