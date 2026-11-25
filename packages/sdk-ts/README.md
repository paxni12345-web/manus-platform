# @agent/sdk (TypeScript)

Zero-dependency TypeScript SDK for the Manus / Iris autonomous agent platform.

## Quickstart

```ts
import { AgentClient } from "@agent/sdk";

const client = new AgentClient({
  baseUrl: process.env.IRIS_API_BASE ?? "https://api.iris.example.com",
  apiKey: process.env.IRIS_API_KEY ?? "",
});

const tasks = await client.listTasks();
console.log("tasks count:", tasks.items.length);
```

## Streaming Events

```ts
for await (const event of client.streamEvents("task_123")) {
  console.log(event.event, event.data);
}
```

## Webhook Verification (Web Crypto)

```ts
import { verifyWebhookSignature } from "@agent/sdk";

const valid = await verifyWebhookSignature(rawBody, signatureHeader, webhookSecret);
```
