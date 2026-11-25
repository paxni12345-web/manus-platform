import assert from "node:assert/strict";
import { test } from "node:test";
import { computeWebhookSignature, verifyWebhookSignature } from "./webhooks.js";

test("verifyWebhookSignature accepts valid signatures and rejects tampered ones", async () => {
  const payload = JSON.stringify({ event: "task.completed", task_id: "t1" });
  const secret = "whsec_test_secret";
  const sig = await computeWebhookSignature(payload, secret);

  assert.equal(await verifyWebhookSignature(payload, sig, secret), true);
  assert.equal(await verifyWebhookSignature(payload, `sha256=${sig}`, secret), true);
  assert.equal(await verifyWebhookSignature(payload, "0".repeat(64), secret), false);
  assert.equal(await verifyWebhookSignature(payload, sig, "wrong_secret"), false);
  assert.equal(await verifyWebhookSignature(payload, "", secret), false);
  assert.equal(await verifyWebhookSignature(payload, sig, ""), false);
});
