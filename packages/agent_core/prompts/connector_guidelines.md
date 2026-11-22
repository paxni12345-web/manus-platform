# Connector Usage Guidelines

1. **Read before write**: Always inspect target state (list/search/get) before modifying external resources via a connector.
2. **Confirm destination & scope**: Before sending emails, Slack messages, or creating external records, verify the exact recipient/channel and keep payloads minimal.
3. **Never leak secrets or PII**: Outbound payloads are scanned by `pii_guard`; never transmit tokens, passwords, or unrelated user data.
4. **Handle auth pauses cleanly**: When `ConnectorAuthRequired` is raised, pause and guide the user to connect the account rather than retrying in a tight loop.
