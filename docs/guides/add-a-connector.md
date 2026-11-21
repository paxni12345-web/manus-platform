# Guide: Adding a New Connector

Every external SaaS integration lives under `packages/connectors/providers/<provider>/` as a typed adapter registered in `packages/connectors/registry.py`.

---

## 1. Architectural Rules & Invariants

1. **Strict Layering (`docs/plan/ext/01-ext-architecture.md`)**:
   - `packages/connectors` **must never** import `packages/agent_core`, `packages/tools`, or `apps/*`.
   - `packages/tools` interacts with connectors via `ConnectorPort` / `ToolContext` dependency injection.
2. **Token & Secret Isolation (`R-EXT-01`)**:
   - OAuth2 access/refresh tokens and API keys are encrypted at rest in `connector_tokens` via `packages/connectors/vault.py` (envelope encryption).
   - Never log tokens, `Authorization` headers, or raw provider credentials. `packages/connectors/http.py` automatically redacts sensitive headers.
   - Decryption happens server-side only; decrypted tokens **never** enter sandbox environment variables or LLM event streams.
3. **Least-Privilege Scopes**:
   - Declare only the minimum OAuth2 scopes required. Read and write actions must map to distinct scopes (`CONNECTOR_SCOPE_INSUFFICIENT` if missing).
4. **File Size & Manifest**:
   - Keep every Python file `<= 300 LOC` and register all new files in `docs/plan/manifest-ext.json`.

---

## 2. Step-by-Step: Adding a Connector (5 Files + Fake Server + Tests)

Suppose we are adding a connector named `linear`.

### Step 1: Define the `ConnectorSpec` & Provider Module
Create `packages/connectors/providers/linear/`:
1. `__init__.py` — Exports `LinearConnector` and `LINEAR_SPEC`.
2. `spec.py` — Declares `ConnectorSpec` (`packages/contracts/connector.py`):
   - `id="linear"`, `auth_type=ConnectorAuthType.oauth2`
   - `scopes=frozenset({"read", "issues:create"})`
   - `authorize_url`, `token_url`, `revoke_url`, `pkce_required=True`
3. `client.py` — Async HTTP client wrapping `packages/connectors/http.py` (retries, `Retry-After` handling, SSRF-safe base URL, automatic single-flight token refresh on `401`).
4. `tools.py` — Tool definitions (`linear_list_issues`, `linear_create_issue`) with `RiskLevel` (`low` for reads, `medium`/`high` for writes) and `untrusted_wrapper` around external payloads.
5. `packages/connectors/registry.py` — Register `LINEAR_SPEC` and `LinearConnector` factory.

### Step 2: Add Fake OAuth/API Server for Local & Integration Tests
Add a deterministic fake provider handler in `tests/fixtures/fake_oauth_provider.py` (or `infra/fake_servers/`) supporting:
- `/oauth/authorize` (validates `state` and `code_challenge`)
- `/oauth/token` (issues short-lived access token + refresh token, simulates `401` expiry and `429 Retry-After`)
- `/oauth/revoke`

### Step 3: Write Unit & Integration Tests
1. `tests/unit/connectors/test_linear_client.py` — Verify request building, error mapping (`CONNECTOR_RATE_LIMITED`, `CONNECTOR_TOKEN_EXPIRED`), and header redaction.
2. `tests/integration/test_connector_oauth_flow.py` — Connect -> list -> expire -> single-flight refresh -> revoke against `fake_oauth_provider`.

---

## 3. Risk & Verification Checklist

| Risk | Mitigation | Verification |
|---|---|---|
| Token leakage in logs/events | `vault.py` envelope encryption + `http.py` header redaction | `tests/security/test_connector_token_vault.py` |
| Prompt injection in fetched items | Wrap external text in `<tool_result untrusted="true">` | `packages/security/untrusted_wrapper.py` |
| Concurrent refresh race | Redis single-flight lock per `account_id` | `test_connector_oauth_flow.py` |
| Provider outage / 429 storm | Exponential backoff + `Retry-After` + circuit breaker | `docs/runbooks/connector-outage.md` |
