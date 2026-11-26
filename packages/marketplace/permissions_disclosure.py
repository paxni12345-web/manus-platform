"""Human-readable pre-install permissions disclosure generator."""

from __future__ import annotations

from dataclasses import dataclass

from packages.contracts.marketplace import Listing

_PERMISSION_DESCRIPTIONS: dict[str, tuple[str, str]] = {
    "files:read": ("Read workspace files", "low"),
    "files:write": ("Create or modify workspace files", "medium"),
    "network:http": ("Make outbound HTTP requests to external APIs", "medium"),
    "llm:generate": ("Invoke language model completions", "low"),
    "secrets:use": ("Use configured workspace connector credentials", "high"),
    "sandbox:exec": ("Execute commands inside isolated sandbox", "high"),
    "billing:read": ("View workspace billing usage", "medium"),
}


@dataclass(frozen=True)
class PermissionItem:
    """Single disclosed permission with human-readable explanation and risk level."""

    scope: str
    description: str
    risk_level: str


@dataclass(frozen=True)
class PermissionDisclosure:
    """Complete pre-install consent summary for a marketplace listing."""

    listing_id: str
    title: str
    version: str
    items: tuple[PermissionItem, ...]
    summary_text: str


def build_disclosure(listing: Listing) -> PermissionDisclosure:
    """Generate a clear, complete pre-install disclosure for every manifest scope."""
    items: list[PermissionItem] = []
    for scope in listing.permissions:
        desc, risk = _PERMISSION_DESCRIPTIONS.get(
            scope, (f"Access capability '{scope}'", "medium")
        )
        items.append(PermissionItem(scope=scope, description=desc, risk_level=risk))

    if not items:
        summary = f"{listing.title} v{listing.version} requests no special permissions."
    else:
        lines = [f"{listing.title} v{listing.version} requests:"]
        for item in items:
            lines.append(
                f"- [{item.risk_level.upper()}] {item.scope}: {item.description}"
            )
        summary = "\n".join(lines)

    return PermissionDisclosure(
        listing_id=listing.id,
        title=listing.title,
        version=listing.version,
        items=tuple(items),
        summary_text=summary,
    )
