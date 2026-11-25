# SSO & SCIM Troubleshooting Runbook

## 1. Domain Verification Failures (`ORG_PERMISSION_DENIED`)
- **Symptom**: `/v1/sso/{org}/login` returns `403` with `Domain '<domain>' is not verified for SSO`.
- **Check**:
  1. Query `GET /v1/orgs/{id}/sso` and inspect `txt_record_name` (`_manus-verify.<domain>`) and `txt_value`.
  2. Verify DNS propagation (`dig TXT _manus-verify.<domain>`).
  3. Trigger `POST /v1/orgs/{id}/sso/domain/verify` once the TXT record is visible.

## 2. OIDC Callback Errors (`AUTH_UNAUTHORIZED` / `AUTH_TOKEN_EXPIRED`)
- **Issuer / Audience mismatch**: Confirm `config.issuer` matches the `iss` claim in the ID token and `config.client_id` matches `aud`.
- **Nonce mismatch**: Ensure browser cookies/session state are preserved across the IdP redirect and the callback is not replayed.
- **Expired token**: Check server NTP clock sync (allowed clock skew is `60s`).

## 3. SAML 2.0 Assertion Rejections
- **Invalid signature**: Confirm the IdP X.509 PEM certificate (`idp_cert_pem`) matches the signing key currently active on the IdP.
- **Replay detected**: SAML assertion `ID`s are single-use until `NotOnOrAfter + max_clock_skew_seconds`. Re-initiate login from `/v1/sso/{org}/login`.
- **Audience mismatch**: Ensure the IdP sends `<saml:Audience>` matching `config.entity_id`.

## 4. SSO Enforcement & Owner Break-Glass
- When `sso_enforced=true`, personal OAuth and password logins are blocked (`403 AUTH_FORBIDDEN`) for org members.
- Active organization **owners** can recover access using break-glass login (`break_glass=True`) if the IdP is unavailable.

## 5. SCIM 2.0 Provisioning & Deactivation (`401 AUTH_UNAUTHORIZED`)
- **401 Unauthorized**: SCIM bearer tokens are hashed (`sha256`) at rest. Verify the token has not been revoked and is sent as `Authorization: Bearer <token>`.
- **Deactivation**: `PATCH /scim/v2/Users/{id}` with `{"op": "replace", "path": "active", "value": false}` immediately revokes all active sessions and tokens for that user.
