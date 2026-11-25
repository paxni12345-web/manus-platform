# Ext2 Connector Token Handling

Guidelines for storing, refreshing, and revoking OAuth 2.0 tokens and API keys for Ext2 connectors.

## Rules

1. **Envelope Encryption**: All connector credentials are encrypted at rest using per-tenant KMS data keys.
2. **No Plaintext Logging**: Secrets, `Authorization` headers, and webhook signing secrets are redacted from logs, traces, and event replays.
3. **Least-Privilege Scopes**: Request read-only scopes by default (`mode: ro`).
4. **Immediate Revocation**: Disconnecting a connector revokes the OAuth refresh token upstream and purges cached credentials.
