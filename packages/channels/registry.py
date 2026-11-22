"""Channel adapter registry enforcing feature flags and org policies.

Callers: Gateway, webhook router, API channel routers.
Constraints: Disabled channels reject webhooks and sends.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from packages.channels.base import ChannelAdapter
from packages.contracts.channels import ChannelConfig, ChannelKind
from packages.contracts.errors import AppError, ErrorCode


@dataclass(slots=True)
class ChannelRegistry:
    """In-memory registry of ChannelAdapters and org-level ChannelConfig policies."""

    _adapters: dict[ChannelKind, ChannelAdapter] = field(default_factory=dict)
    _configs: dict[tuple[str, ChannelKind], ChannelConfig] = field(default_factory=dict)
    _global_flags: dict[ChannelKind, bool] = field(
        default_factory=lambda: {kind: True for kind in ChannelKind}
    )

    def register_adapter(self, adapter: ChannelAdapter) -> None:
        """Register an adapter for its declared ChannelKind."""
        self._adapters[adapter.channel] = adapter

    def set_global_flag(self, channel: ChannelKind, enabled: bool) -> None:
        """Enable or disable a channel globally via feature flag."""
        self._global_flags[channel] = enabled

    def set_org_config(self, config: ChannelConfig) -> None:
        """Store or update an organization's channel configuration."""
        self._configs[(config.org_id, config.channel)] = config

    def get_org_config(self, org_id: str, channel: ChannelKind) -> ChannelConfig | None:
        """Return org config if configured."""
        return self._configs.get((org_id, channel))

    def is_enabled(self, channel: ChannelKind, *, org_id: str | None = None) -> bool:
        """Return True iff global flag is on and org config (if any) is enabled."""
        if not self._global_flags.get(channel, False):
            return False
        if org_id is None:
            return True
        cfg = self._configs.get((org_id, channel))
        return True if cfg is None else bool(cfg.enabled)

    def get_adapter(
        self, channel: ChannelKind, *, org_id: str | None = None
    ) -> ChannelAdapter:
        """Return registered adapter if enabled, else raise AppError."""
        if not self.is_enabled(channel, org_id=org_id):
            raise AppError(
                ErrorCode.TOOL_POLICY_DENIED,
                f"Channel {channel.value} is disabled.",
            )
        adapter = self._adapters.get(channel)
        if adapter is None:
            raise AppError(
                ErrorCode.NOT_FOUND_TASK,
                f"No adapter registered for channel {channel.value}.",
            )
        return adapter

    def list_enabled_channels(self, *, org_id: str | None = None) -> list[ChannelKind]:
        """Return all registered and enabled channels."""
        return [kind for kind in self._adapters if self.is_enabled(kind, org_id=org_id)]


__all__ = ["ChannelRegistry"]
