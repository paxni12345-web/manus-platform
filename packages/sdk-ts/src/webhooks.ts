const encoder = new TextEncoder();

function toBytes(input: string | Uint8Array): Uint8Array {
  return typeof input === "string" ? encoder.encode(input) : input;
}

function constantTimeEqual(a: Uint8Array, b: Uint8Array): boolean {
  if (a.length !== b.length) {
    return false;
  }
  let diff = 0;
  for (let i = 0; i < a.length; i += 1) {
    diff |= (a[i] ?? 0) ^ (b[i] ?? 0);
  }
  return diff === 0;
}

export async function computeWebhookSignature(
  payload: string | Uint8Array,
  secret: string,
): Promise<string> {
  const key = await globalThis.crypto.subtle.importKey(
    "raw",
    toBytes(secret) as unknown as BufferSource,
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );
  const sig = await globalThis.crypto.subtle.sign(
    "HMAC",
    key,
    toBytes(payload) as unknown as BufferSource,
  );
  return Array.from(new Uint8Array(sig))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

export async function verifyWebhookSignature(
  payload: string | Uint8Array,
  signature: string,
  secret: string,
): Promise<boolean> {
  if (!secret || !signature) {
    return false;
  }
  let candidate = signature.trim().toLowerCase();
  if (candidate.startsWith("sha256=")) {
    candidate = candidate.slice(7);
  }
  const expected = await computeWebhookSignature(payload, secret);
  return constantTimeEqual(toBytes(expected), toBytes(candidate));
}
