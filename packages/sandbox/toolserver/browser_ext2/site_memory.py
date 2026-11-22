"""Per-site/session learned navigation memory to reduce repeat-visit steps.

Callers: browser_ext2 element_resolver, pagination/menu handlers.
Constraints: ADR-003 compliant; scoped to session/profile.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class SiteKnowledge:
    """Learned structural hints for a single domain within a session."""

    domain: str
    menu_selectors: dict[str, str] = field(default_factory=dict)
    pagination_pattern: str = ""
    pagination_selector: str = ""
    search_selector: str = ""
    visit_count: int = 0


class SiteMemory:
    """In-session memory of learned selectors and pagination styles per domain."""

    def __init__(self, session_id: str) -> None:
        self.session_id = session_id
        self._sites: dict[str, SiteKnowledge] = {}

    def record_menu(self, domain: str, label: str, selector: str) -> None:
        """Remember a working menu selector for a domain."""
        site = self._sites.setdefault(domain, SiteKnowledge(domain=domain))
        site.menu_selectors[label.strip().lower()] = selector

    def record_pagination(self, domain: str, pattern: str, selector: str) -> None:
        """Remember the pagination style and selector for a domain."""
        site = self._sites.setdefault(domain, SiteKnowledge(domain=domain))
        site.pagination_pattern = pattern
        site.pagination_selector = selector

    def record_visit(self, domain: str) -> int:
        """Increment and return visit count for a domain."""
        site = self._sites.setdefault(domain, SiteKnowledge(domain=domain))
        site.visit_count += 1
        return site.visit_count

    def get(self, domain: str) -> SiteKnowledge | None:
        """Return learned knowledge for domain, if any."""
        return self._sites.get(domain)

    def lookup_menu(self, domain: str, label: str) -> str | None:
        """Return cached selector for a menu item if known."""
        site = self._sites.get(domain)
        if site is None:
            return None
        return site.menu_selectors.get(label.strip().lower())

    def plan_steps(
        self,
        domain: str,
        goal_menu: str,
        *,
        discovery_steps: int = 4,
    ) -> int:
        """Estimate steps needed: 1 direct step if learned, else discovery_steps."""
        if self.lookup_menu(domain, goal_menu) is not None:
            return 1
        return discovery_steps
