"""FastAPI webhook receiver example (FastAPI รับ webhook + ตรวจลายเซ็น)."""

from __future__ import annotations

import os

from agent_sdk.webhooks import verify_webhook_signature
from fastapi import FastAPI, Header, HTTPException, Request

app = FastAPI(title="IrisWebhookReceiver")


@app.post("/webhook")
async def receive_webhook(
    request: Request,
    x_iris_signature: str | None = Header(default=None),
) -> dict[str, bool]:
    """Verify incoming Iris webhook HMAC signature before processing."""
    secret = os.environ.get("IRIS_WEBHOOK_SECRET", "")
    body = await request.body()
    if (
        not secret
        or not x_iris_signature
        or not verify_webhook_signature(body, x_iris_signature, secret)
    ):
        raise HTTPException(status_code=401, detail="Invalid signature")
    return {"ok": True}
