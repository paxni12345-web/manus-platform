# Spec-Driven Connectors

Ext2 introduces declarative, **spec-driven connectors** generated from OpenAPI 3.x specifications and validated manifests.

## How It Works

1. **Connector Manifest (`connector.yaml`)**: Declares `id`, `auth_type` (`oauth2`, `api_key`, `service_account`), `mode` (`ro` default or `rw` with approval gates), and rate limits.
2. **OpenAPI Binding**: Operations are mapped from `openapi.json` / `openapi.yaml` into typed agent tools.
3. **Default Read-Only Posture**: Financial, database, and production connectors default to `mode: ro`. Any write, send, or payment operation requires explicit human-in-the-loop approval.

## Lifecycle

- Scaffold with `scripts/new_connector.py`
- Validate completeness with `scripts/check_connectors.py`
- Register in the org connector catalog with least-privilege scopes
