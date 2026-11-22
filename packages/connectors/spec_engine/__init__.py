"""Declarative spec-driven connector engine."""

from __future__ import annotations

from packages.connectors.spec_engine.connector import SpecConnector
from packages.connectors.spec_engine.loader import load_all_specs, load_spec

__all__ = ["SpecConnector", "load_all_specs", "load_spec"]
