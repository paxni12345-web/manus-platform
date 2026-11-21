# Runbook: Browser Takeover Support (Black Screen / Unresponsive Input)

**Scope**: Troubleshooting `E5` Browser Takeover (`GET /v1/tasks/{id}/takeover`, `WS /v1/tasks/{id}/takeover/ws`) when users see a black screen, WS disconnect, or cannot send mouse/keyboard input (`R-EXT-10`).

---

## 1. Common Symptoms & Causes

| Symptom | Likely Cause | Error / Indicator |
|---|---|---|
| Black screen in viewer | `Xvfb` / `x11vnc` crashed or sandbox container reaped | `sandbox_status != running` |
| WS immediately closes (`4401`/`4403`) | Expired/invalid signed WS token or wrong user (`user_id` mismatch) | `TAKEOVER_CONFLICT` / `403` |
| Viewer loads but clicks/keys ignored | Takeover not activated (`state=requested` read-only) or rate limit hit | `TAKEOVER_RATE_LIMITED` (`429`) |
| Cannot activate takeover | Task already `released` or expired (`15m` default TTL) | `TAKEOVER_EXPIRED` (`410`) |

---

## 2. Step-by-Step Triage

1. **Check Takeover & Task State**:
   ```bash
   curl -fsS "${API_BASE_URL}/v1/tasks/${TASK_ID}/takeover" \
     -H "Authorization: Bearer ${TOKEN}" | jq .
   ```
   Confirm `state` is `active` (not `requested`, `released`, or `expired`).
2. **Verify Sandbox Health**:
   Check sandbox container status (`docker ps` or provider API) and confirm `toolserver` is reachable from worker/API proxy.
3. **Check VNC / WebSocket Proxy**:
   Inspect `apps/api/routers/takeover.py` logs for WS upgrade errors, TLS/proxy timeout (`proxy_read_timeout`), or token TTL expiry.
4. **Check Input Rate Limiter (`input_injector.py`)**:
   Excessive mousemove bursts (`> rate limit`) or oversized text payloads (`> 1024` bytes) are dropped with `TAKEOVER_RATE_LIMITED`. Ask the user to retry normal interaction or paste shorter text.

---

## 3. Recovery

- If `state == "expired"`, have the agent re-trigger `request_takeover` or restart the step.
- If `x11vnc` crashed inside a healthy sandbox, restart the VNC supervisor process inside the sandbox or fail the step cleanly so a fresh sandbox is provisioned.
