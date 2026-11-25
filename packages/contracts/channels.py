"""Channel gateway configuration and external identity linking contracts.

Callers: packages/channels, db repositories, API channel routers, worker, and UI.
Constraints: Contracts layer only (no domain/DB); credentials_ref stores vault refs.
"""

from __future__ import annotations

import re
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.contracts.common import UlidStr, UtcDateTime

_VAULT_REF_RE = re.compile(r"^[a-z0-9][a-z0-9._:/-]{2,127}$")
_RAW_SECRET_PREFIXES = (
    "sk-",
    "ghp_",
    "gho_",
    "xoxb-",
    "xoxp-",
    "aiza",
    "bearer ",
    "basic ",
)
_BOT_TOKEN_RE = re.compile(r"^\d{6,}:[a-z0-9_-]{16,}$", re.IGNORECASE)


class ChannelKind(StrEnum):
    """Supported Ext2 messaging channels (all 25 platforms)."""

    web_widget = "web_widget"
    line_oa = "line_oa"
    telegram = "telegram"
    discord = "discord"
    whatsapp = "whatsapp"
    facebook_messenger = "facebook_messenger"
    instagram_dm = "instagram_dm"
    slack = "slack"
    microsoft_teams = "microsoft_teams"
    google_chat = "google_chat"
    wechat_official = "wechat_official"
    kakaotalk = "kakaotalk"
    viber = "viber"
    zalo = "zalo"
    sms_twilio = "sms_twilio"
    email_inbound = "email_inbound"
    matrix = "matrix"
    mattermost = "mattermost"
    rocket_chat = "rocket_chat"
    zulip = "zulip"
    twitch_chat = "twitch_chat"
    webex = "webex"
    intercom_inbox = "intercom_inbox"
    zendesk_messaging = "zendesk_messaging"
    band = "band"


class GroupPolicyMode(StrEnum):
    """Behavior rules inside multi-user group rooms or channels."""

    mention_only = "mention_only"
    disabled = "disabled"
    allowlist = "allowlist"


class ChannelConfig(BaseModel):
    """Organization-scoped configuration for an external chat channel."""

    model_config = ConfigDict(extra="forbid")

    channel: ChannelKind
    org_id: UlidStr | str = Field(min_length=2, max_length=128)
    enabled: bool = False
    credentials_ref: str = Field(min_length=3, max_length=128)
    allowed_users: list[str] = Field(default_factory=list, max_length=500)
    group_policy: GroupPolicyMode = GroupPolicyMode.mention_only

    @field_validator("credentials_ref")
    @classmethod
    def _validate_credentials_ref(cls, value: str) -> str:
        cleaned = value.strip()
        lower = cleaned.lower()
        if any(ch.isspace() for ch in cleaned):
            raise ValueError("credentials_ref must not contain whitespace")
        if any(lower.startswith(prefix) for prefix in _RAW_SECRET_PREFIXES):
            raise ValueError(
                "credentials_ref must reference vault, not hold a raw secret"
            )
        if _BOT_TOKEN_RE.match(cleaned):
            raise ValueError(
                "credentials_ref must reference vault, not hold a raw bot token"
            )
        if not _VAULT_REF_RE.match(cleaned):
            raise ValueError(
                "credentials_ref must match vault ref pattern "
                "^[a-z0-9][a-z0-9._:/-]{2,127}$"
            )
        return cleaned

    @field_validator("allowed_users")
    @classmethod
    def _validate_allowed_users(cls, value: list[str]) -> list[str]:
        seen: set[str] = set()
        normalized: list[str] = []
        for item in value:
            cleaned = item.strip()
            if not cleaned:
                raise ValueError("allowed_users must not contain empty entries")
            if cleaned not in seen:
                seen.add(cleaned)
                normalized.append(cleaned)
        return normalized


class ExternalIdentity(BaseModel):
    """Linked mapping between an external channel account and an internal user."""

    model_config = ConfigDict(extra="forbid")

    channel: ChannelKind
    external_id: str = Field(min_length=1, max_length=256)
    user_id: UlidStr | str = Field(min_length=2, max_length=128)
    linked_at: UtcDateTime


__all__ = [
    "ChannelConfig",
    "ChannelKind",
    "ExternalIdentity",
    "GroupPolicyMode",
]
