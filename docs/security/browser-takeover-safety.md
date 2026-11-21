# Security Policy: Browser Takeover Safety & Access Control

**Scope**: `E5` Human-in-the-loop Browser Takeover (`apps/api/routers/takeover.py`, `packages/sandbox/toolserver/services/browser_controller.py`, `packages/contracts/takeover.py`) (`R-EXT-10`, `R-EXT-11`).

---

## 1. Threat Model & Invariants

1. **Strict Ownership & Signed WS Tokens (`R-EXT-10`)**:
   - `WS /v1/tasks/{id}/takeover/ws` requires a short-TTL signed token bound to both `task_id` and `user_id` (`packages/security/signed_urls.py`).
   - Another user (even within the same org without task ownership/permission) cannot attach to or hijack an active takeover session (`403` / `TAKEOVER_CONFLICT`).
2. **State Machine Enforcement**:
   - Valid transitions: `requested -> active -> released` (or `expired` on TTL timeout).
   - `x11vnc` starts **read-only by default** while `state == requested`; input injection is enabled only after `POST /v1/tasks/{id}/takeover/activate` transitions state to `active`.
3. **Input Bounds & Rate Limiting**:
   - `InputEvent` (`packages/contracts/takeover.py`) validates coordinates, key names, and text length (`<= 1024` chars).
   - `input_injector.py` enforces per-session rate limits and drops floods with `TAKEOVER_RATE_LIMITED` (`429`).
4. **Encrypted Browser Profile Vault (`R-EXT-11`)**:
   - `packages/sandbox/profile_vault.py` encrypts persisted cookies/localStorage per `user_id`. Profiles are never shared across users or exported in task deliverables.
5. **Auditability**:
   - Takeover request, activation, release, and expiration emit `TakeoverRequested`, `TakeoverActive`, and `TakeoverReleased` events to the task timeline.

---

## 2. Verification

- `tests/security/test_takeover_hijack.py`: Confirms cross-user WS hijack attempts fail and oversized/flooded input events are dropped.
- `tests/integration/test_takeover_flow.py`: Verifies full `requested -> active -> released` lifecycle.
