"""Browser permission prompt policy (auto-deny geo, camera, mic, notifications).

Callers: browser_controller and unit tests.
Constraints: Pure Python + stdlib; deny-by-default; <80 LOC.
"""

from __future__ import annotations

from dataclasses import dataclass, field

_DEFAULT_DENIED_PERMISSIONS = frozenset(
    {
        "geolocation",
        "camera",
        "microphone",
        "notifications",
        "midi",
        "clipboard-read",
        "clipboard-write",
    }
)


@dataclass
class PermissionPromptPolicy:
    """Enforces deny-by-default for sensitive browser permission prompts."""

    denied: frozenset[str] = field(default_factory=lambda: _DEFAULT_DENIED_PERMISSIONS)
    allowed: frozenset[str] = field(default_factory=frozenset)
    audit_log: list[tuple[str, bool]] = field(default_factory=list)

    def handle_request(self, permission: str) -> bool:
        """Return True only if explicitly allowed; deny all others by default."""
        norm = permission.strip().lower()
        granted = norm in self.allowed and norm not in self.denied
        self.audit_log.append((norm, granted))
        return granted
