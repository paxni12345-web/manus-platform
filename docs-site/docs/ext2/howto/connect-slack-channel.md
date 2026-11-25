# Connect Slack Channel (via Ext1 Slack Connector)

> **Release Scope Note:** Ext2 native channels enabled in this release are `web_widget`, `line_oa`, `telegram`, and `discord` (paired with `line_ext`). Slack channel notifications and interactive approval workflows bridge via the existing **Ext1 Slack connector**.

## Setup Steps

1. Navigate to **Settings -> Connectors -> Slack (Ext1)** and complete the OAuth 2.0 installation.
2. Grant the minimum required scopes (`chat:write`, `channels:read`, `commands`).
3. Configure the target approval channel ID in your workspace policy.
4. Test interactive approval buttons using the `examples/ext2/25_approval_slack_bot` bridge example.
