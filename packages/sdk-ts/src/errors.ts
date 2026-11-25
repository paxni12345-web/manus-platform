export interface ErrorResponsePayload {
  code?: string;
  message?: string;
  detail?: string;
  retryable?: boolean;
  request_id?: string | null;
  hint?: string | null;
  details?: Record<string, unknown>;
}

export interface AgentSDKErrorOptions {
  code?: string;
  statusCode?: number;
  retryable?: boolean;
  requestId?: string | null;
  hint?: string | null;
  details?: Record<string, unknown>;
}

export class AgentSDKError extends Error {
  readonly code: string;
  readonly statusCode: number;
  readonly retryable: boolean;
  readonly requestId: string | null;
  readonly hint: string | null;
  readonly details: Record<string, unknown>;

  constructor(message: string, options: AgentSDKErrorOptions = {}) {
    super(message);
    this.name = new.target.name;
    this.code = options.code ?? "INTERNAL_ERROR";
    this.statusCode = options.statusCode ?? 500;
    this.retryable = options.retryable ?? false;
    this.requestId = options.requestId ?? null;
    this.hint = options.hint ?? null;
    this.details = options.details ?? {};
  }
}

export class AuthenticationError extends AgentSDKError {}
export class ForbiddenError extends AgentSDKError {}
export class QuotaExceededError extends AgentSDKError {}
export class RateLimitedError extends AgentSDKError {}
export class NotFoundError extends AgentSDKError {}
export class ConflictError extends AgentSDKError {}
export class ValidationError extends AgentSDKError {}
export class ServerError extends AgentSDKError {}

type ErrorConstructor = new (
  message: string,
  options?: AgentSDKErrorOptions,
) => AgentSDKError;

const CODE_MAP: Record<string, ErrorConstructor> = {
  AUTH_UNAUTHORIZED: AuthenticationError,
  AUTH_TOKEN_EXPIRED: AuthenticationError,
  TRIGGER_SIGNATURE_INVALID: AuthenticationError,
  AUTH_FORBIDDEN: ForbiddenError,
  TOOL_POLICY_DENIED: ForbiddenError,
  ORG_PERMISSION_DENIED: ForbiddenError,
  SKILL_SIGNATURE_INVALID: ForbiddenError,
  SKILL_POLICY_REJECTED: ForbiddenError,
  QUOTA_EXCEEDED: QuotaExceededError,
  RATE_LIMITED: RateLimitedError,
  QUOTA_CONCURRENT_LIMIT: RateLimitedError,
  LLM_RATE_LIMITED: RateLimitedError,
  SCHEDULE_QUOTA_EXCEEDED: RateLimitedError,
  NOT_FOUND_TASK: NotFoundError,
  NOT_FOUND_FILE: NotFoundError,
  MEMORY_NOT_FOUND: NotFoundError,
  INVALID_TRANSITION: ConflictError,
  TOOL_NEEDS_APPROVAL: ConflictError,
  TAKEOVER_CONFLICT: ConflictError,
  TAKEOVER_EXPIRED: ConflictError,
  VALIDATION_ERROR: ValidationError,
  PATH_TRAVERSAL: ValidationError,
  LLM_CONTEXT_TOO_LONG: ValidationError,
  SANDBOX_UNAVAILABLE: ServerError,
  SANDBOX_TIMEOUT: ServerError,
  LLM_OVERLOADED: ServerError,
  INTERNAL_ERROR: ServerError,
};

const STATUS_MAP: Record<number, ErrorConstructor> = {
  400: ValidationError,
  401: AuthenticationError,
  402: QuotaExceededError,
  403: ForbiddenError,
  404: NotFoundError,
  409: ConflictError,
  410: ConflictError,
  422: ValidationError,
  429: RateLimitedError,
};

export function errorFromResponse(
  statusCode: number,
  payload?: ErrorResponsePayload | null,
  fallbackMessage = "API request failed",
): AgentSDKError {
  const rawCode = payload?.code;
  const code = rawCode ?? "INTERNAL_ERROR";
  const message = payload?.message ?? payload?.detail ?? fallbackMessage;
  const retryable =
    payload?.retryable ?? (statusCode === 429 || statusCode === 502 || statusCode === 503 || statusCode === 504);

  const Ctor =
    (rawCode ? CODE_MAP[rawCode] : undefined) ??
    STATUS_MAP[statusCode] ??
    (statusCode >= 500 ? ServerError : AgentSDKError);

  return new Ctor(message, {
    code,
    statusCode,
    retryable,
    requestId: payload?.request_id ?? null,
    hint: payload?.hint ?? null,
    details: payload?.details ?? {},
  });
}
