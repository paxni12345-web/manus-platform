# Runbook: Channel Webhook Failures

Diagnose and resolve failing inbound/outbound webhooks for `web_widget`, `line_oa`, `telegram`, and `discord`.

## Symptoms

- Elevated `401 Unauthorized` / `403 Forbidden` on `/api/v1/channels/*/webhook`
- Messages delayed or missing in channel threads

## Diagnosis & Remediation

1. **Signature Mismatch**: Verify the channel secret in Vault matches the provider console (`X-Line-Signature`, `X-Telegram-Bot-Api-Secret-Token`, Ed25519 for Discord).
2. **Clock Skew**: Confirm server NTP sync (replay protection rejects timestamps > 5 minutes old).
3. **Rate Limits / 429**: Check provider quota and enable exponential backoff on outbound queue workers.
