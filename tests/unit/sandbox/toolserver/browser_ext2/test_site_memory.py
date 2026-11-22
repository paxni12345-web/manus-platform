"""Unit tests for browser_ext2.site_memory."""

from __future__ import annotations

from packages.sandbox.toolserver.browser_ext2.site_memory import SiteMemory


def test_repeat_visit_uses_fewer_steps() -> None:
    mem = SiteMemory(session_id="sess-1")
    first_steps = mem.plan_steps("docs.local", "Invoices", discovery_steps=4)
    assert first_steps == 4

    mem.record_visit("docs.local")
    mem.record_menu("docs.local", "Invoices", "#nav-invoices")
    mem.record_pagination("docs.local", "pagination_next", "a.next-page")

    second_steps = mem.plan_steps("docs.local", "Invoices", discovery_steps=4)
    assert second_steps < first_steps
    assert second_steps == 1
    assert mem.lookup_menu("docs.local", "invoices") == "#nav-invoices"
