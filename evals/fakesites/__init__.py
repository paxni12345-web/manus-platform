"""Deterministic fakesite harness for offline E31 browser and verification evals.

Callers: E31 site servers, evals/fakesites/launcher.py, and site unit tests.
Constraints: Fictional brands only (Rule #19); never targets external hosts.
"""

from __future__ import annotations

from evals.fakesites.faults import FaultConfig, FaultInjector
from evals.fakesites.framework import FakeSiteApp, FakeSiteServer, SiteResponse
from evals.fakesites.state_inspector import StateInspector

__all__ = [
    "FakeSiteApp",
    "FakeSiteServer",
    "FaultConfig",
    "FaultInjector",
    "SiteResponse",
    "StateInspector",
]
