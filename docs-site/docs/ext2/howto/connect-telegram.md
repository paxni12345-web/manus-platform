# Connect Telegram Bot (`telegram`)

Enable Iris inside Telegram groups or direct chats using the `telegram` native channel.

## Prerequisites

- A bot token created via `@BotFather`

## Steps

1. Create a bot with `@BotFather` using `/newbot` and copy the bot token.
2. In **Settings -> Channels -> Telegram**, paste the bot token and set a webhook secret token.
3. Iris registers the webhook automatically (`setWebhook`) with `X-Telegram-Bot-Api-Secret-Token`.
4. Send `/start` to your bot to verify round-trip delivery.
