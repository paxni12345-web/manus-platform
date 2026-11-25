# agent-sdk (Python)

Official synchronous and asynchronous Python SDK for the Manus / Iris platform.

## Installation

```bash
pip install -e packages/sdk-python
```

## Quickstart

```python
import os
from agent_sdk import Client

client = Client(
    base_url=os.environ.get("IRIS_API_BASE", "https://api.iris.example.com"),
    api_key=os.environ.get("IRIS_API_KEY", ""),
)
page = client.tasks.list()
print(f"{len(page.get('items', []))} tasks listed")
```

## Async & Streaming

```python
from agent_sdk import AsyncClient

async with AsyncClient(
    base_url="https://api.iris.example.com", api_key="..."
) as client:
    task = await client.tasks.create(prompt="Summarize quarterly metrics")
    async for event in client.stream_events(task.id):
        print(event.event, event.data)
```

## Webhook Verification

```python
from agent_sdk.webhooks import verify_webhook_signature

is_valid = verify_webhook_signature(raw_body, signature_header, webhook_secret)
```
