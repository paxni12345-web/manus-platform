# Ext2 Messaging Channels

Iris Ext2 enables multi-channel agent conversations across web and messaging platforms.

## Native Channels Enabled in This Release

The following Ext2 native channels are enabled in this release:

- `web_widget` — Embeddable chat widget for websites and web apps
- `line_oa` — LINE Official Account (paired with `line_ext` for rich flex/approval cards)
- `telegram` — Telegram Bot API integration
- `discord` — Discord Bot / Gateway integration

> **Note on Slack & Other Channels:** Slack approval workflows and channel bridging are supported via the existing **Ext1 Slack connector** rather than as a native Ext2 channel in this release. See [Connect Slack Channel](../howto/connect-slack-channel.md).

## Security & Approval Model

- Inbound webhooks are verified using per-channel HMAC/Ed25519 signatures.
- External message sends, broadcasts, and connector mutations pause for explicit human approval when policy requires it.
- All channel events are normalized into the unified `ChannelInboundEvent` / `ChannelOutboundMessage` contract.
