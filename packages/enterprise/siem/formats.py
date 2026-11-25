"""SIEM event model and CEF, OCSF, and JSONL formatters."""

from __future__ import annotations

import json
from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SiemFormat(StrEnum):
    """Supported SIEM serialization formats."""

    cef = "cef"
    ocsf = "ocsf"
    jsonl = "jsonl"


class SiemEvent(BaseModel):
    """Normalized enterprise security/audit event for SIEM export."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    event_id: str
    org_id: str
    timestamp: datetime
    event_type: str
    severity: Literal["low", "medium", "high", "critical"] = "medium"
    actor_id: str = ""
    resource: str = ""
    outcome: Literal["success", "failure", "denied"] = "success"
    attributes: dict[str, str | int | float | bool] = Field(default_factory=dict)


_CEF_SEVERITY: dict[str, int] = {
    "low": 3,
    "medium": 5,
    "high": 8,
    "critical": 10,
}

_OCSF_SEVERITY_ID: dict[str, int] = {
    "low": 2,
    "medium": 3,
    "high": 4,
    "critical": 5,
}


def _escape_cef(value: str) -> str:
    return value.replace("\\", "\\\\").replace("|", "\\|").replace("=", "\\=")


def format_cef(event: SiemEvent) -> str:
    """Format a SiemEvent as a Common Event Format (CEF) v0 line."""
    sev = _CEF_SEVERITY[event.severity]
    ext_parts = [
        f"externalId={_escape_cef(event.event_id)}",
        f"rt={int(event.timestamp.timestamp() * 1000)}",
        f"suser={_escape_cef(event.actor_id)}",
        f"cs1={_escape_cef(event.org_id)}",
        "cs1Label=org_id",
        f"outcome={event.outcome}",
    ]
    if event.resource:
        ext_parts.append(f"dhost={_escape_cef(event.resource)}")
    for key, val in sorted(event.attributes.items()):
        ext_parts.append(f"{_escape_cef(key)}={_escape_cef(str(val))}")
    header = (
        f"CEF:0|Manus|Enterprise|1.0|{_escape_cef(event.event_type)}|"
        f"{_escape_cef(event.event_type)}|{sev}|"
    )
    return header + " ".join(ext_parts)


def format_ocsf(event: SiemEvent) -> dict[str, object]:
    """Format a SiemEvent as an OCSF API Activity / Security event dictionary."""
    return {
        "class_uid": 6003,
        "class_name": "API Activity",
        "category_uid": 6,
        "category_name": "Application Activity",
        "activity_name": event.event_type,
        "severity_id": _OCSF_SEVERITY_ID[event.severity],
        "severity": event.severity,
        "time": event.timestamp.isoformat(),
        "status": event.outcome,
        "metadata": {
            "version": "1.1.0",
            "product": {"name": "Manus Enterprise", "vendor_name": "Manus"},
            "uid": event.event_id,
        },
        "actor": {"user": {"uid": event.actor_id, "org": {"uid": event.org_id}}},
        "resources": [{"uid": event.resource}] if event.resource else [],
        "unmapped": dict(event.attributes),
    }


def format_jsonl(events: list[SiemEvent]) -> str:
    """Format a batch of SiemEvents as newline-delimited JSON."""
    return "\n".join(event.model_dump_json() for event in events)


def format_batch(events: list[SiemEvent], fmt: SiemFormat) -> str:
    """Serialize a batch of SiemEvents according to the requested SiemFormat."""
    if fmt == SiemFormat.cef:
        return "\n".join(format_cef(e) for e in events)
    if fmt == SiemFormat.ocsf:
        return "\n".join(json.dumps(format_ocsf(e), sort_keys=True) for e in events)
    return format_jsonl(events)
