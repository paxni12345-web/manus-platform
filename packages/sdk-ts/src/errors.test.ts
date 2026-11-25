import assert from "node:assert/strict";
import { test } from "node:test";
import {
  AgentSDKError,
  AuthenticationError,
  ConflictError,
  ForbiddenError,
  NotFoundError,
  QuotaExceededError,
  RateLimitedError,
  ServerError,
  ValidationError,
  errorFromResponse,
} from "./errors.js";

test("errorFromResponse maps error codes and HTTP statuses", () => {
  assert.ok(errorFromResponse(401, { code: "AUTH_UNAUTHORIZED" }) instanceof AuthenticationError);
  assert.ok(errorFromResponse(403, { code: "AUTH_FORBIDDEN" }) instanceof ForbiddenError);
  assert.ok(errorFromResponse(402, { code: "QUOTA_EXCEEDED" }) instanceof QuotaExceededError);
  assert.ok(errorFromResponse(429, { code: "RATE_LIMITED" }) instanceof RateLimitedError);
  assert.ok(errorFromResponse(404, { code: "NOT_FOUND_TASK" }) instanceof NotFoundError);
  assert.ok(errorFromResponse(409, { code: "INVALID_TRANSITION" }) instanceof ConflictError);
  assert.ok(errorFromResponse(422, { code: "VALIDATION_ERROR" }) instanceof ValidationError);
  assert.ok(errorFromResponse(503, { code: "SANDBOX_UNAVAILABLE" }) instanceof ServerError);

  assert.ok(errorFromResponse(401, {}) instanceof AuthenticationError);
  assert.ok(errorFromResponse(404, {}) instanceof NotFoundError);
  assert.ok(errorFromResponse(502, {}) instanceof ServerError);
  assert.ok(errorFromResponse(418, {}) instanceof AgentSDKError);
});
