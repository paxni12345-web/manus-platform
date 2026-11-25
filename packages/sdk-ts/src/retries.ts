export interface RetryPolicy {
  maxRetries: number;
  baseDelayMs: number;
  maxDelayMs: number;
  jitterRatio: number;
}

export const DEFAULT_RETRY_POLICY: RetryPolicy = {
  maxRetries: 3,
  baseDelayMs: 250,
  maxDelayMs: 8000,
  jitterRatio: 0.2,
};

const IDEMPOTENT_METHODS = new Set(["GET", "HEAD", "OPTIONS", "PUT", "DELETE"]);
const RETRYABLE_STATUSES = new Set([408, 429, 500, 502, 503, 504]);

export function hasIdempotencyKey(headers?: HeadersInit): boolean {
  if (!headers) {
    return false;
  }
  const normalized = new Headers(headers);
  const val = normalized.get("idempotency-key");
  return val !== null && val.trim().length > 0;
}

export function isRetryableRequest(method: string, headers?: HeadersInit): boolean {
  if (IDEMPOTENT_METHODS.has(method.toUpperCase())) {
    return true;
  }
  return hasIdempotencyKey(headers);
}

export function computeBackoffMs(attempt: number, policy: RetryPolicy): number {
  const exp = Math.min(policy.maxDelayMs, policy.baseDelayMs * 2 ** attempt);
  const jitter = exp * policy.jitterRatio * (Math.random() * 2 - 1);
  return Math.max(0, Math.round(exp + jitter));
}

function defaultSleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export async function retryFetch(
  fetchImpl: typeof fetch,
  input: string,
  init: RequestInit,
  policy: Partial<RetryPolicy> = {},
  sleepFn: (ms: number) => Promise<void> = defaultSleep,
): Promise<Response> {
  const cfg: RetryPolicy = { ...DEFAULT_RETRY_POLICY, ...policy };
  const method = (init.method ?? "GET").toUpperCase();
  const maxAttempts = isRetryableRequest(method, init.headers) ? cfg.maxRetries : 0;

  let lastError: unknown;
  for (let attempt = 0; attempt <= maxAttempts; attempt += 1) {
    try {
      const response = await fetchImpl(input, init);
      if (attempt < maxAttempts && RETRYABLE_STATUSES.has(response.status)) {
        await sleepFn(computeBackoffMs(attempt, cfg));
        continue;
      }
      return response;
    } catch (err) {
      lastError = err;
      if (attempt >= maxAttempts) {
        throw err;
      }
      await sleepFn(computeBackoffMs(attempt, cfg));
    }
  }
  throw lastError;
}
