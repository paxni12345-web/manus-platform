# Runbook: Connector API Breaking Change

Handle upstream third-party API schema or endpoint changes in spec-driven connectors.

## Detection

- Connector tool calls failing with `400`/`404`/`422` or Pydantic response validation errors

## Remediation

1. Fetch the provider's latest OpenAPI spec and diff against the connector's `openapi.json`.
2. Update the spec and regenerate bindings; run `python scripts/check_connectors.py`.
3. Verify `mode: ro` and `requires_approval` flags remain intact before deploying.
