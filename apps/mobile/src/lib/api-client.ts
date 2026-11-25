/**
 * Typed REST API client for mobile with single-flight 401 refresh and normalized errors.
 */

import type {
  AuthTokenResponse, CancelTaskResponse, CreateTaskRequest, ErrorCode, ErrorResponse,
  FileRef, JsonDict, OAuthCallbackRequest, OAuthProvider, OkResponse, Page, PageParams,
  PostTaskMessageRequest, PresignedUploadResponse, ReplayResponse, SignedUrl,
  TaskDetailResponse, TaskFilesResponse, TaskResponse, TaskSummary, UpdateMeRequest,
  UploadCompleteRequest, UploadRequest, UsageResponse, UserProfileResponse,
} from "@agent/contracts";

import {
  clearSessionTokens,
  getMemoryAccessToken,
  saveSessionTokens,
} from "./secure-store";

export interface ApiClientErrorParams {
  readonly status: number;
  readonly code: ErrorCode;
  readonly message: string;
  readonly retryable?: boolean;
  readonly hint?: string | null;
  readonly requestId?: string | null;
  readonly details?: JsonDict;
}

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: ErrorCode;
  readonly retryable: boolean;
  readonly hint: string | null;
  readonly requestId: string | null;
  readonly details: JsonDict | undefined;

  constructor(params: ApiClientErrorParams) {
    super(params.message);
    this.name = "ApiClientError";
    this.status = params.status;
    this.code = params.code;
    this.retryable = params.retryable ?? false;
    this.hint = params.hint ?? null;
    this.requestId = params.requestId ?? null;
    this.details = params.details;
  }
}

export function isApiClientError(err: unknown): err is ApiClientError {
  return err instanceof ApiClientError;
}

export interface ApiClientConfig {
  readonly baseUrl?: string;
  readonly fetchImpl?: typeof fetch;
  readonly getToken?: () => string | null;
  readonly setToken?: (token: string, expiresIn?: number) => Promise<void> | void;
  readonly onClearSession?: () => Promise<void> | void;
  readonly onAuthFailure?: (error: ApiClientError) => void;
}

export interface ApiRequestOptions {
  readonly method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  readonly body?: unknown;
  readonly headers?: Record<string, string>;
  readonly signal?: AbortSignal;
  readonly skipAuthRefresh?: boolean;
}

const STATUS_ERROR_CODES: Readonly<Record<number, ErrorCode>> = {
  401: "AUTH_UNAUTHORIZED",
  403: "AUTH_FORBIDDEN",
  404: "NOT_FOUND_TASK",
  409: "INVALID_TRANSITION",
  422: "VALIDATION_ERROR",
  429: "RATE_LIMITED",
  503: "SANDBOX_UNAVAILABLE",
  504: "SANDBOX_TIMEOUT",
};

function isErrorResponsePayload(value: unknown): value is ErrorResponse {
  if (typeof value !== "object" || value === null) return false;
  const candidate = value as Record<string, unknown>;
  return typeof candidate.code === "string" && typeof candidate.message === "string";
}

async function parseErrorResponse(response: Response): Promise<ApiClientError> {
  const rawText = await response.text().catch(() => "");
  if (rawText) {
    try {
      const parsed: unknown = JSON.parse(rawText);
      if (isErrorResponsePayload(parsed)) {
        return new ApiClientError({
          status: response.status,
          code: parsed.code,
          message: parsed.message,
          retryable: Boolean(parsed.retryable),
          hint: parsed.hint ?? null,
          requestId: parsed.request_id ?? null,
          details: parsed.details,
        });
      }
    } catch {
      // Non-JSON error body falls back to status code mapping.
    }
  }
  return new ApiClientError({
    status: response.status,
    code: STATUS_ERROR_CODES[response.status] ?? "INTERNAL_ERROR",
    message: rawText || response.statusText || `HTTP ${response.status}`,
    retryable: response.status === 429 || response.status >= 500,
  });
}

function shouldSkipRefresh(path: string, explicitSkip?: boolean): boolean {
  return Boolean(
    explicitSkip ||
      path === "/v1/auth/refresh" ||
      path === "/v1/auth/logout" ||
      path.startsWith("/v1/auth/oauth/"),
  );
}

const enc = encodeURIComponent;

export function getApiBaseUrl(): string {
  const raw = process.env.EXPO_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
  return raw.replace(/\/+$/, "");
}

export class ApiClient {
  readonly baseUrl: string;
  private readonly fetchImpl: typeof fetch;
  private readonly getToken: () => string | null;
  private readonly setToken: (token: string, expiresIn?: number) => Promise<void> | void;
  private readonly onClearSession: () => Promise<void> | void;
  private readonly onAuthFailure?: (error: ApiClientError) => void;
  private refreshInFlight: Promise<string> | null = null;

  constructor(config: ApiClientConfig = {}) {
    this.baseUrl = (config.baseUrl ?? getApiBaseUrl()).replace(/\/+$/, "");
    this.fetchImpl = config.fetchImpl ?? ((input, init) => fetch(input, init));
    this.getToken = config.getToken ?? getMemoryAccessToken;
    this.setToken =
      config.setToken ??
      ((token, expiresIn) => saveSessionTokens({ accessToken: token, expiresInSeconds: expiresIn }));
    this.onClearSession = config.onClearSession ?? (() => clearSessionTokens());
    this.onAuthFailure = config.onAuthFailure;
  }

  private async performRefresh(): Promise<string> {
    if (this.refreshInFlight) return this.refreshInFlight;
    this.refreshInFlight = (async () => {
      const res = await this.fetchImpl(`${this.baseUrl}/v1/auth/refresh`, {
        method: "POST",
        headers: { Accept: "application/json" },
      });
      if (!res.ok) throw await parseErrorResponse(res);
      const data = (await res.json()) as AuthTokenResponse;
      await this.setToken(data.access_token, data.expires_in);
      return data.access_token;
    })();
    try {
      return await this.refreshInFlight;
    } finally {
      this.refreshInFlight = null;
    }
  }

  async request<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
    return this.executeWithRetry<T>(path, options, false);
  }

  private async executeWithRetry<T>(
    path: string,
    options: ApiRequestOptions,
    hasRetried: boolean,
  ): Promise<T> {
    const headers = new Headers(options.headers);
    headers.set("Accept", "application/json");
    const token = this.getToken();
    if (token && !headers.has("Authorization")) {
      headers.set("Authorization", `Bearer ${token}`);
    }
    const bodyInit = options.body === undefined ? undefined : JSON.stringify(options.body);
    if (bodyInit !== undefined) headers.set("Content-Type", "application/json");

    const response = await this.fetchImpl(`${this.baseUrl}${path}`, {
      method: options.method ?? "GET",
      headers,
      body: bodyInit,
      signal: options.signal,
    });

    if (response.status === 401 && !hasRetried && !shouldSkipRefresh(path, options.skipAuthRefresh)) {
      let refreshedToken: string;
      try {
        refreshedToken = await this.performRefresh();
      } catch (refreshErr) {
        await this.onClearSession();
        const normalized = isApiClientError(refreshErr)
          ? refreshErr
          : new ApiClientError({ status: 401, code: "AUTH_TOKEN_EXPIRED", message: "Session refresh failed" });
        this.onAuthFailure?.(normalized);
        throw normalized;
      }
      return this.executeWithRetry<T>(
        path,
        { ...options, headers: { ...(options.headers ?? {}), Authorization: `Bearer ${refreshedToken}` } },
        true,
      );
    }

    if (!response.ok) {
      const apiErr = await parseErrorResponse(response);
      if (response.status === 401 && hasRetried) {
        await this.onClearSession();
        this.onAuthFailure?.(apiErr);
      }
      throw apiErr;
    }
    if (response.status === 204) return undefined as T;
    return (await response.json()) as T;
  }

  oauthCallback = async (provider: OAuthProvider, body: OAuthCallbackRequest): Promise<AuthTokenResponse> => {
    const res = await this.request<AuthTokenResponse>(`/v1/auth/oauth/${enc(provider)}/callback`, {
      method: "POST",
      body,
      skipAuthRefresh: true,
    });
    await this.setToken(res.access_token, res.expires_in);
    return res;
  };
  logout = (): Promise<OkResponse> =>
    this.request<OkResponse>("/v1/auth/logout", { method: "POST", skipAuthRefresh: true }).finally(() =>
      this.onClearSession(),
    );
  getMe = (): Promise<UserProfileResponse> => this.request("/v1/me");
  updateMe = (body: UpdateMeRequest): Promise<UserProfileResponse> =>
    this.request("/v1/me", { method: "PATCH", body });
  createTask = (body: CreateTaskRequest): Promise<TaskResponse> =>
    this.request("/v1/tasks", { method: "POST", body });
  listTasks = (params: PageParams = {}): Promise<Page<TaskSummary>> => {
    const q = new URLSearchParams();
    if (params.cursor) q.set("cursor", params.cursor);
    if (params.limit !== undefined) q.set("limit", String(params.limit));
    const qs = q.toString();
    return this.request(qs ? `/v1/tasks?${qs}` : "/v1/tasks");
  };
  getTask = (taskId: string): Promise<TaskDetailResponse> => this.request(`/v1/tasks/${enc(taskId)}`);
  postTaskMessage = (taskId: string, body: PostTaskMessageRequest): Promise<OkResponse> =>
    this.request(`/v1/tasks/${enc(taskId)}/messages`, { method: "POST", body });
  cancelTask = (taskId: string): Promise<CancelTaskResponse> =>
    this.request(`/v1/tasks/${enc(taskId)}/cancel`, { method: "POST" });
  listTaskFiles = (taskId: string): Promise<TaskFilesResponse> =>
    this.request(`/v1/tasks/${enc(taskId)}/files`);
  getFileSignedUrl = (fileId: string): Promise<SignedUrl> => this.request(`/v1/files/${enc(fileId)}`);
  requestUpload = (body: UploadRequest): Promise<PresignedUploadResponse> =>
    this.request("/v1/uploads", { method: "POST", body });
  completeUpload = (fileId: string, body: UploadCompleteRequest = {}): Promise<FileRef> =>
    this.request(`/v1/uploads/${enc(fileId)}/complete`, { method: "POST", body });
  getTaskReplay = (taskId: string): Promise<ReplayResponse> =>
    this.request(`/v1/tasks/${enc(taskId)}/replay`);
  getUsage = (): Promise<UsageResponse> => this.request("/v1/usage");
  registerPushToken = (expoPushToken: string, platform: "ios" | "android"): Promise<OkResponse> =>
    this.request("/v1/notifications/push-token", { method: "POST", body: { token: expoPushToken, platform } });
}

export const createApiClient = (config: ApiClientConfig = {}): ApiClient => new ApiClient(config);
export const apiClient = createApiClient();
