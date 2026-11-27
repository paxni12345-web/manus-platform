import { errorFromResponse, type ErrorResponsePayload } from "./errors.js";
import { FilesResource, type FileRef, type FileTransport } from "./files.js";
import { retryFetch, type RetryPolicy } from "./retries.js";
import { streamSSE, type SSEStreamOptions, type TaskEvent } from "./sse.js";

export interface AgentClientOptions {
  baseUrl?: string;
  apiKey?: string;
  fetchImpl?: typeof fetch;
  retryPolicy?: Partial<RetryPolicy>;
}

export interface TaskSummary {
  id: string;
  title?: string;
  mode?: string;
  status: string;
  spent_usd?: string | number;
  created_at?: string;
}

export interface TaskRecord extends TaskSummary {
  prompt?: string;
}

export interface MessageRecord {
  id?: string;
  task_id?: string;
  role: string;
  content: string;
  created_at?: string;
}

export interface TaskDetail {
  id?: string;
  status?: string;
  task?: TaskRecord;
  messages: MessageRecord[];
  files: FileRef[];
}

export interface TaskPage {
  items: TaskSummary[];
  next_cursor?: string | null;
  has_more?: boolean;
}

export interface OkResponse {
  ok: boolean;
}

export interface CreateTaskInput {
  prompt: string;
  mode?: string;
  idempotencyKey?: string;
}

export interface ScheduleRecord {
  id: string;
  name: string;
  cron_expr: string;
  timezone: string;
  prompt: string;
  enabled: boolean;
}

export interface ApiKeyRecord {
  id: string;
  name: string;
  prefix?: string;
  scopes?: string[];
  created_at?: string;
}

export interface CreateApiKeyResponse {
  id: string;
  name: string;
  key: string;
  prefix?: string;
}

function redactKey(apiKey: string): string {
  if (!apiKey) return "<empty>";
  return apiKey.length <= 8 ? "***" : `${apiKey.slice(0, 4)}...${apiKey.slice(-2)}`;
}

function idemHeaders(key?: string): Record<string, string> | undefined {
  return key ? { "Idempotency-Key": key } : undefined;
}

export class AgentClient implements FileTransport {
  readonly baseUrl: string;
  private readonly apiKey: string;
  private readonly fetchImpl: typeof fetch;
  private readonly retryPolicy: Partial<RetryPolicy>;
  readonly files: FilesResource;

  readonly tasks = {
    create: (input: CreateTaskInput) =>
      this.requestJson<TaskRecord>("POST", "/v1/tasks", {
        json: { prompt: input.prompt, mode: input.mode ?? "fast" },
        headers: idemHeaders(input.idempotencyKey),
      }),
    get: (taskId: string) => this.requestJson<TaskDetail>("GET", `/v1/tasks/${taskId}`),
    list: (opts: { status?: string; cursor?: string; limit?: number } = {}) => {
      const params: Record<string, string> = {};
      if (opts.status) params.status = opts.status;
      if (opts.cursor) params.cursor = opts.cursor;
      if (opts.limit !== undefined) params.limit = String(opts.limit);
      return this.requestJson<TaskPage>("GET", "/v1/tasks", { params });
    },
    cancel: (taskId: string, opts: { idempotencyKey?: string } = {}) =>
      this.requestJson<OkResponse>("POST", `/v1/tasks/${taskId}/cancel`, {
        headers: idemHeaders(opts.idempotencyKey),
      }),
  };

  readonly messages = {
    send: (
      taskId: string,
      input: { content: string; attachments?: string[]; idempotencyKey?: string },
    ) =>
      this.requestJson<OkResponse>("POST", `/v1/tasks/${taskId}/messages`, {
        json: {
          content: input.content,
          ...(input.attachments ? { attachments: input.attachments } : {}),
        },
        headers: idemHeaders(input.idempotencyKey),
      }),
  };

  readonly schedules = {
    list: async () =>
      (await this.requestJson<{ schedules?: ScheduleRecord[] }>("GET", "/v1/schedules"))
        .schedules ?? [],
    create: (input: { name: string; cron_expr: string; prompt: string; timezone?: string }) =>
      this.requestJson<ScheduleRecord>("POST", "/v1/schedules", {
        json: { ...input, timezone: input.timezone ?? "Asia/Bangkok" },
      }),
    delete: (scheduleId: string) =>
      this.requestJson<{ deleted: boolean }>("DELETE", `/v1/schedules/${scheduleId}`),
  };

  readonly keys = {
    list: () => this.requestJson<ApiKeyRecord[]>("GET", "/v1/api-keys"),
    create: (input: { name: string; scopes?: string[] }) =>
      this.requestJson<CreateApiKeyResponse>("POST", "/v1/api-keys", { json: input }),
    revoke: (keyId: string) => this.requestJson<OkResponse>("DELETE", `/v1/api-keys/${keyId}`),
  };

  readonly org = {
    list: async () =>
      (await this.requestJson<{ orgs?: Array<Record<string, unknown>> }>("GET", "/v1/orgs")).orgs ??
      [],
    create: (input: { name: string; slug: string }) =>
      this.requestJson<Record<string, unknown>>("POST", "/v1/orgs", { json: input }),
    get: (slug: string) => this.requestJson<Record<string, unknown>>("GET", `/v1/orgs/${slug}`),
  };

  readonly extensions = {
    listSkills: async () =>
      (await this.requestJson<{ skills?: Array<Record<string, unknown>> }>("GET", "/v1/skills"))
        .skills ?? [],
    listConnectors: async () =>
      (
        await this.requestJson<{ accounts?: Array<Record<string, unknown>> }>(
          "GET",
          "/v1/connectors",
        )
      ).accounts ?? [],
  };

  constructor(options: AgentClientOptions = {}) {
    this.baseUrl = (options.baseUrl ?? "https://api.iris.example.com").replace(/\/+$/, "");
    this.apiKey = options.apiKey ?? "";
    this.fetchImpl = options.fetchImpl ?? fetch;
    this.retryPolicy = options.retryPolicy ?? {};
    this.files = new FilesResource(this);
  }

  toString(): string {
    return `AgentClient(baseUrl=${this.baseUrl}, apiKey=${redactKey(this.apiKey)})`;
  }

  toJSON(): Record<string, string> {
    return { baseUrl: this.baseUrl, apiKey: redactKey(this.apiKey) };
  }

  listTasks(opts?: { status?: string; cursor?: string; limit?: number }): Promise<TaskPage> {
    return this.tasks.list(opts);
  }

  streamEvents(
    taskId: string,
    options: Omit<SSEStreamOptions, "fetchImpl"> = {},
  ): AsyncIterableIterator<TaskEvent> {
    const headers: Record<string, string> = { ...(options.headers ?? {}) };
    if (this.apiKey) headers.Authorization = `Bearer ${this.apiKey}`;
    return streamSSE(`${this.baseUrl}/v1/tasks/${taskId}/events`, {
      ...options,
      headers,
      fetchImpl: this.fetchImpl,
    });
  }

  private buildUrl(path: string, params?: Record<string, string>): string {
    const base = path.startsWith("http") ? path : `${this.baseUrl}${path}`;
    if (!params || Object.keys(params).length === 0) return base;
    return `${base}?${new URLSearchParams(params).toString()}`;
  }

  private buildHeaders(extra?: Record<string, string>): Record<string, string> {
    const headers: Record<string, string> = { ...(extra ?? {}) };
    if (this.apiKey) headers.Authorization = `Bearer ${this.apiKey}`;
    return headers;
  }

  async requestJson<T>(
    method: string,
    path: string,
    options: {
      json?: unknown;
      body?: Uint8Array;
      params?: Record<string, string>;
      headers?: Record<string, string>;
    } = {},
  ): Promise<T> {
    const headers = this.buildHeaders(options.headers);
    let body: BodyInit | undefined;
    if (options.json !== undefined) {
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(options.json);
    } else if (options.body !== undefined) {
      body = options.body as unknown as BodyInit;
    }

    const resp = await retryFetch(
      this.fetchImpl,
      this.buildUrl(path, options.params),
      { method, headers, body },
      this.retryPolicy,
    );
    if (!resp.ok) {
      const payload = (await resp.json().catch(() => null)) as ErrorResponsePayload | null;
      throw errorFromResponse(resp.status, payload, resp.statusText || "Request failed");
    }
    return (await resp.json().catch(() => ({}))) as T;
  }

  async requestBytes(
    method: string,
    path: string,
    options: { params?: Record<string, string> } = {},
  ): Promise<Uint8Array> {
    const resp = await retryFetch(
      this.fetchImpl,
      this.buildUrl(path, options.params),
      { method, headers: this.buildHeaders() },
      this.retryPolicy,
    );
    if (!resp.ok) {
      const payload = (await resp.json().catch(() => null)) as ErrorResponsePayload | null;
      throw errorFromResponse(resp.status, payload, resp.statusText || "Request failed");
    }
    return new Uint8Array(await resp.arrayBuffer());
  }
}
