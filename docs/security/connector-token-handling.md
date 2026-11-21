# Security Policy: Connector OAuth Token Encryption, Rotation & Revocation

**Scope**: `E1` Connector credentials (`packages/connectors/vault.py`, `packages/connectors/http.py`, `apps/api/routers/connectors.py`) (`R-EXT-01`).

---

## 1. Lifecycle Controls

| Stage | Control & Implementation |
|---|---|
| **Authorization (OAuth2 PKCE)** | `POST /v1/connectors/{id}/connect` generates a cryptographic `state` nonce + PKCE `code_verifier` stored in Redis (`oauth:state:{nonce}`, `TTL=10m`, bound to `user_id` and `org_id`). |
| **Encryption at Rest** | `packages/connectors/vault.py` encrypts `access_token` and `refresh_token` using envelope encryption (per-record DEK wrapped by master KEK from `SecretsConfig`) before storing in `connector_tokens`. |
| **Key Rotation** | Envelope encryption tracks `key_version` (`kid`). Rotating the KEK re-wraps DEKs without invalidating active user sessions. |
| **Single-Flight Refresh** | Concurrent tool calls encountering `401` acquire a Redis lock (`oauth:refresh:{account_id}`) so only one refresh request executes; others wait and reuse the refreshed token. |
| **Log & Sandbox Isolation** | `packages/connectors/http.py` redacts `Authorization`, `Cookie`, and token fields from logs/errors. Decrypted tokens **never** enter sandbox env, LLM prompts, or `task_events`. |
| **Revocation** | `DELETE /v1/connectors/accounts/{id}` calls the provider's revocation endpoint (best-effort), deletes/zeroizes `connector_tokens`, and sets status to `revoked`. |

---

## 2. Verification

- `tests/security/test_connector_token_vault.py`: Asserts tokens never appear in structured logs, SSE events, HTTP responses, or sandbox environment variables.
- `tests/integration/test_connector_oauth_flow.py`: Exercises connect -> use -> expire -> single-flight refresh -> revoke.
