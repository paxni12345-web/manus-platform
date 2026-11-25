# Connect LINE Official Account (`line_oa`)

Connect your LINE Official Account to Iris using the `line_oa` native channel (paired with `line_ext`).

## Prerequisites

- A LINE Developers account with a Messaging API channel
- Channel Secret and Channel Access Token (long-lived)

## Steps

1. In **Settings -> Channels -> LINE OA**, enter your **Channel ID**, **Channel Secret**, and **Channel Access Token**.
2. Copy the generated webhook URL: `https://<your-domain>/api/v1/channels/line_oa/webhook`.
3. Paste the webhook URL into the LINE Developers Console and enable **Use webhook**.
4. Verify the `X-Line-Signature` check passes using the **Test Webhook** button.

## Notes

- Reply tokens are single-use and expire quickly; Iris falls back to push messages only when approved.
- Broadcasts and mass-send actions require human approval.
