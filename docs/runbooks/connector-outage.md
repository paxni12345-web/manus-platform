# Runbook: Connector Provider Outage, Rate Limits & Mass Token Expiry

**Scope**: External SaaS connector outages (`CONNECTOR_PROVIDER_DOWN` `503`), provider throttling (`CONNECTOR_RATE_LIMITED` `429`), or widespread OAuth token expiry (`CONNECTOR_TOKEN_EXPIRED` `401`).

---

## 1. Symptoms & Alert Triggers

- Elevated `CONNECTOR_PROVIDER_DOWN` (`503`) or `CONNECTOR_RATE_LIMITED` (`429`) error rates in `packages/observability/logging.py`.
- Surge in `ConnectorAuthRequired` events emitted to active tasks or `connector_accounts.status = 'expired'`.
- Users report connector tool calls failing or repeated OAuth re-connect prompts.

---

## 2. Quick Triage

1. **Check Platform & Connector Status**:
   ```bash
   curl -fsS "${API_BASE_URL:-http://localhost:8000}/v1/status" | jq .
   ```
2. **Inspect Structured Logs (Never Print Raw Tokens)**:
   Filter by `connector_id`, `error_code`, and `http_status` (`401`, `429`, `503`). Confirm `packages/connectors/http.py` is redacting `Authorization` headers.
3. **Verify Upstream Provider Status**:
   Check the provider's status page (Google Workspace, GitHub, Slack, Notion) to distinguish upstream downtime from credential/app-secret rotation.

---

## 3. Mitigation Procedures

### A. Provider Outage (`503`) or Rate Limit Storm (`429`)
1. Confirm `packages/connectors/http.py` respects `Retry-After` headers and circuit breaker thresholds.
2. If a single provider is severely degraded and causing worker queue backpressure, temporarily disable the connector via the kill switch (`packages/platform/kill_switch.py`):
   ```bash
   # Propagates via Redis pub/sub within <= 5s (R-EXT-16)
   curl -X POST "${API_BASE_URL}/v1/admin/kill-switch" \
     -H "Authorization: Bearer ${ADMIN_TOKEN}" \
     -d '{"target": "connector:<provider_id>", "enabled": false, "reason": "upstream outage"}'
   ```
3. Re-enable once upstream error rates return to baseline.

### B. Mass Token Expiry (`401` / Revoked OAuth App)
1. Check if the OAuth client secret or signing key was rotated or if the provider invalidated refresh tokens.
2. Verify Redis single-flight refresh locks (`oauth:refresh:{account_id}`) are not deadlocked.
3. If refresh tokens are permanently invalidated by the provider, mark affected accounts `expired` so the UI prompts users to re-authorize cleanly (`ConnectorAuthRequired`).
