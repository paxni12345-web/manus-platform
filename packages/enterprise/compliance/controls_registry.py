"""Compliance controls registry loading SOC 2 / ISO 27001 controls & collectors."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from typing import Any, Protocol

import yaml

from packages.contracts.enterprise import ComplianceControl, EvidenceRecord

_DEFAULT_CONTROLS_DIR = Path(__file__).resolve().parent / "controls"


class EvidenceCollector(Protocol):
    """Protocol implemented by all automated compliance evidence collectors."""

    control: ComplianceControl

    def collect(self, org_id: str, snapshot: Mapping[str, Any]) -> EvidenceRecord:
        """Collect signed evidence for the control from an org snapshot."""
        ...


@dataclass(frozen=True, slots=True)
class ControlEntry:
    """Registered control metadata paired with its collector (or manual flag)."""

    control: ComplianceControl
    frameworks: tuple[str, ...]
    frequency_hours: int
    collector: EvidenceCollector | None


class ControlsRegistry:
    """Registry of SOC 2 / ISO 27001 controls and their automated collectors."""

    def __init__(self, entries: dict[str, ControlEntry] | None = None) -> None:
        self._entries: dict[str, ControlEntry] = dict(entries or {})

    @classmethod
    def discover(cls, controls_dir: Path | None = None) -> ControlsRegistry:
        """Discover all controls and load their collector classes from disk."""
        root = controls_dir or _DEFAULT_CONTROLS_DIR
        entries: dict[str, ControlEntry] = {}
        for yaml_path in sorted(root.glob("*/control.yaml")):
            raw = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
            ctrl_id = str(raw["id"])
            frameworks = tuple(str(f) for f in raw.get("frameworks", ["SOC2"]))
            automated = bool(raw.get("automated", True))
            freq = int(raw.get("frequency_hours", 24))
            owner_role = str(raw.get("owner_role", "security_ops"))

            collector: EvidenceCollector | None = None
            collector_ref = "manual_process"
            if automated:
                mod_name = (
                    f"packages.enterprise.compliance.controls.{ctrl_id}.collector"
                )
                mod = import_module(mod_name)
                cls_name = (
                    "".join(part.capitalize() for part in ctrl_id.split("_"))
                    + "Collector"
                )
                collector_cls = getattr(mod, cls_name)
                collector = collector_cls()
                collector_ref = f"{mod_name}.{cls_name}"

            control = ComplianceControl(
                id=ctrl_id,
                framework=frameworks[0] if frameworks else "SOC2",
                title=str(raw["title"]),
                collector_ref=collector_ref,
                automated=automated,
                owner_role=owner_role,
            )
            entries[ctrl_id] = ControlEntry(
                control=control,
                frameworks=frameworks,
                frequency_hours=freq,
                collector=collector,
            )
        return cls(entries)

    def list_controls(self, framework: str | None = None) -> list[ControlEntry]:
        """Return all registered controls, optionally filtered by framework."""
        if framework is None:
            return list(self._entries.values())
        return [e for e in self._entries.values() if framework in e.frameworks]

    def get(self, control_id: str) -> ControlEntry | None:
        """Return a single registered ControlEntry by ID."""
        return self._entries.get(control_id)


__all__ = ["ControlEntry", "ControlsRegistry", "EvidenceCollector"]
