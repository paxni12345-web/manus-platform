# Channels API (`ext2`)

REST & webhook endpoints for managing Ext2 messaging channels (`web_widget`, `line_oa`, `telegram`, `discord`).

## Endpoints

### `GET /api/v1/channels`
List configured channels for the current organization.

### `POST /api/v1/channels/{channel_type}/webhook`
Inbound webhook receiver for `line_oa`, `telegram`, and `discord`. Validates provider signature before enqueuing.

### `POST /api/v1/channels/{channel_id}/test`
Send a synthetic health-check event to verify channel connectivity.
