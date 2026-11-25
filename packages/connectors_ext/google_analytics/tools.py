"""Google Analytics 4 connector response formatting and untrusted output helpers."""

from __future__ import annotations

import json
from typing import Any

from packages.security.untrusted_wrapper import wrap_connector_output

CONNECTOR_ID = "google_analytics"


def format_ga4_report(
    payload: dict[str, Any],
    *,
    tool_name: str = "ga4_run_report",
) -> str:
    """Format GA4 report dimensions, metrics, and rows safely."""
    dim_headers = [h.get("name") for h in payload.get("dimensionHeaders", [])]
    metric_headers = [h.get("name") for h in payload.get("metricHeaders", [])]
    summary = {
        "dimensions": dim_headers,
        "metrics": metric_headers,
        "row_count": payload.get("rowCount", len(payload.get("rows", []))),
        "rows": payload.get("rows", []),
    }
    return wrap_connector_output(
        json.dumps(summary, ensure_ascii=False),
        connector_id=CONNECTOR_ID,
        tool_name=tool_name,
    )


__all__ = ["CONNECTOR_ID", "format_ga4_report"]
