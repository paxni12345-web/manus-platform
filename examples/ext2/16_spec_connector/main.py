"""Runnable example: validate a spec-driven connector manifest & OpenAPI file."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class SpecConnectorSummary:
    """Summary of parsed OpenAPI operations for a spec-driven connector."""

    connector_id: str
    default_mode: str
    operation_ids: list[str]
    mutating_operations: list[str]


def summarize_openapi_spec(
    connector_id: str,
    spec: dict[str, Any],
    *,
    default_mode: str = "ro",
) -> SpecConnectorSummary:
    """Extract operation IDs and flag mutating HTTP methods for approval gating."""
    ops: list[str] = []
    mutating: list[str] = []
    paths = spec.get("paths", {})
    if isinstance(paths, dict):
        for _path, methods in paths.items():
            if not isinstance(methods, dict):
                continue
            for method, details in methods.items():
                if not isinstance(details, dict):
                    continue
                op_id = str(details.get("operationId", f"{method}_unnamed"))
                ops.append(op_id)
                if method.lower() in {"post", "put", "patch", "delete"}:
                    mutating.append(op_id)
    return SpecConnectorSummary(
        connector_id=connector_id,
        default_mode=default_mode,
        operation_ids=sorted(ops),
        mutating_operations=sorted(mutating),
    )


def main() -> None:
    """Run a local OpenAPI spec summary demo."""
    sample_spec = {
        "openapi": "3.0.3",
        "paths": {
            "/v1/invoices": {
                "get": {"operationId": "list_invoices"},
                "post": {"operationId": "create_invoice"},
            }
        },
    }
    summary = summarize_openapi_spec("billing_demo", sample_spec, default_mode="ro")
    print(
        json.dumps(
            {
                "connector_id": summary.connector_id,
                "default_mode": summary.default_mode,
                "operation_ids": summary.operation_ids,
                "approval_required": summary.mutating_operations,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
