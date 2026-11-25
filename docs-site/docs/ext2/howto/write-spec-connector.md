# Write a Spec-Driven Connector from OpenAPI

Create a new Ext2 connector from an OpenAPI 3.x specification.

## Steps

1. Prepare `openapi.json` or `openapi.yaml` for the target service.
2. Scaffold the connector directory:

```bash
python scripts/new_connector.py --id my_service --spec path/to/openapi.json
```

3. Review the generated `connector.yaml` and set `mode: ro` by default; mark any mutating endpoints with `requires_approval: true`.
4. Add `README.md` documenting scopes and rate limits.
5. Validate with:

```bash
python scripts/check_connectors.py
```
