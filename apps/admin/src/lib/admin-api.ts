/**
 * Typed HTTP client for `/v1/admin/*` endpoints.
 *
 * Uses @agent/contracts DTOs where applicable and surfaces structured AdminApiError
 * for 403 Forbidden, 404 Not Found, and validation errors.
 */

import type { AdminKillResponse, ErrorResponse, TaskDetailResponse, TaskSummary } from "@agent/contracts";

export class AdminApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly retryable = false,
  ) {
    super(message);
    this.name = "AdminApiError";
  }
}

export interface AdminOverview {
  running_tasks: number;
  queued_tasks: number;
  active_sandboxes: number;
  cost_today_usd: string;
  error_rate_percent: number;
  trends?: { running_tasks?: number; cost_today?: number; error_rate?: number };
}

export interface AdminUser {
  id: string;
  email: string;
  name: string;
  plan: string;
  credits_usd: string;
  status: "active" | "suspended";
  created_at: string;
  last_active_at?: string | null;
}

export interface AdminOrg {
  id: string;
  name: string;
  plan: string;
  member_count: number;
  monthly_spend_usd: string;
  created_at: string;
}

export interface AdminSandbox {
  id: string;
  task_id: string | null;
  pool: string;
  status: "running" | "pooled" | "orphan" | "terminated";
  cpu_cores: number;
  memory_mb: number;
  started_at: string;
}

export interface AdminCostPoint {
  date: string;
  model: string;
  cost_usd: string;
  tokens_in: number;
  tokens_out: number;
  anomaly?: boolean;
}

export interface FeatureFlag {
  key: string;
  description: string;
  enabled: boolean;
  rollout_percent: number;
  rules: Array<{ attribute: string; operator: string; value: string }>;
  updated_at: string;
}

export interface ModerationCase {
  id: string;
  task_id: string;
  user_id: string;
  reason: string;
  severity: "low" | "medium" | "high" | "critical";
  excerpt: string;
  status: "pending" | "approved" | "rejected";
  created_at: string;
}

export interface DlqEntry {
  id: string;
  queue: string;
  task_id: string;
  error_message: string;
  attempts: number;
  failed_at: string;
}

export interface AuditLogEntry {
  id: string;
  actor_id: string;
  actor_email: string;
  action: string;
  target_type: string;
  target_id: string;
  reason?: string | null;
  created_at: string;
}

export interface AnnouncementItem {
  id: string;
  title: string;
  body: string;
  variant: "info" | "warning" | "danger" | "success";
  active: boolean;
  created_at: string;
}

export interface BreakGlassResponse {
  grant_id: string;
  user_id: string;
  expires_at: string;
  audit_id: string;
}

export class AdminApiClient {
  private readonly baseUrl: string;
  private readonly fetchImpl: typeof fetch;

  constructor(
    baseUrl = "",
    fetchImpl: typeof fetch = (input, init) => globalThis.fetch(input, init),
  ) {
    this.baseUrl = baseUrl.replace(/\/+$/, "");
    this.fetchImpl =
      fetchImpl === globalThis.fetch
        ? (input, init) => globalThis.fetch(input, init)
        : fetchImpl;
  }

  private async request<T>(path: string, init?: RequestInit): Promise<T> {
    const response = await this.fetchImpl(`${this.baseUrl}${path}`, {
      ...init,
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers ?? {}),
      },
    });

    if (!response.ok) {
      let code = response.status === 403 ? "AUTH_FORBIDDEN" : "INTERNAL_ERROR";
      let message = `Admin API error (${response.status})`;
      let retryable = response.status >= 500;
      try {
        const errBody = (await response.json()) as Partial<ErrorResponse>;
        if (errBody.code) code = errBody.code;
        if (errBody.message) message = errBody.message;
        if (typeof errBody.retryable === "boolean") retryable = errBody.retryable;
      } catch {
        // Use fallback error metadata when body is not JSON
      }
      throw new AdminApiError(response.status, code, message, retryable);
    }

    return (await response.json()) as T;
  }

  private post<T>(path: string, body?: unknown): Promise<T> {
    return this.request<T>(path, {
      method: "POST",
      ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
    });
  }

  getOverview(): Promise<AdminOverview> {
    return this.request<AdminOverview>("/v1/admin/overview");
  }

  listUsers(query = ""): Promise<{ items: AdminUser[] }> {
    return this.request<{ items: AdminUser[] }>(`/v1/admin/users${query ? `?q=${encodeURIComponent(query)}` : ""}`);
  }

  suspendUser(userId: string, reason: string): Promise<{ ok: boolean }> {
    return this.post<{ ok: boolean }>(`/v1/admin/users/${encodeURIComponent(userId)}/suspend`, { reason });
  }

  requestBreakGlass(userId: string, reason: string): Promise<BreakGlassResponse> {
    return this.post<BreakGlassResponse>(`/v1/admin/users/${encodeURIComponent(userId)}/break-glass`, { reason });
  }

  listOrgs(query = ""): Promise<{ items: AdminOrg[] }> {
    return this.request<{ items: AdminOrg[] }>(`/v1/admin/orgs${query ? `?q=${encodeURIComponent(query)}` : ""}`);
  }

  listTasks(params?: { status?: string; userId?: string }): Promise<{ items: TaskSummary[] }> {
    const sp = new URLSearchParams();
    if (params?.status) sp.set("status", params.status);
    if (params?.userId) sp.set("user_id", params.userId);
    const qs = sp.toString();
    return this.request<{ items: TaskSummary[] }>(`/v1/admin/tasks${qs ? `?${qs}` : ""}`);
  }

  getTaskDetail(taskId: string): Promise<TaskDetailResponse> {
    return this.request<TaskDetailResponse>(`/v1/admin/tasks/${encodeURIComponent(taskId)}`);
  }

  killTask(taskId: string, reason: string): Promise<AdminKillResponse> {
    return this.post<AdminKillResponse>(`/v1/admin/tasks/${encodeURIComponent(taskId)}/kill`, { reason });
  }

  listSandboxes(): Promise<{ items: AdminSandbox[] }> {
    return this.request<{ items: AdminSandbox[] }>("/v1/admin/sandboxes");
  }

  terminateSandbox(sandboxId: string): Promise<{ ok: boolean }> {
    return this.post<{ ok: boolean }>(`/v1/admin/sandboxes/${encodeURIComponent(sandboxId)}/terminate`);
  }

  getCosts(): Promise<{ items: AdminCostPoint[] }> {
    return this.request<{ items: AdminCostPoint[] }>("/v1/admin/costs");
  }

  listFlags(): Promise<{ items: FeatureFlag[] }> {
    return this.request<{ items: FeatureFlag[] }>("/v1/admin/flags");
  }

  updateFlag(flag: FeatureFlag): Promise<FeatureFlag> {
    return this.request<FeatureFlag>(`/v1/admin/flags/${encodeURIComponent(flag.key)}`, {
      method: "PUT",
      body: JSON.stringify(flag),
    });
  }

  listModeration(): Promise<{ items: ModerationCase[] }> {
    return this.request<{ items: ModerationCase[] }>("/v1/admin/moderation");
  }

  decideModeration(caseId: string, decision: "approved" | "rejected", reason: string): Promise<{ ok: boolean; audit_id: string }> {
    return this.post<{ ok: boolean; audit_id: string }>(`/v1/admin/moderation/${encodeURIComponent(caseId)}/decide`, { decision, reason });
  }

  setKillSwitch(enabled: boolean, reason: string): Promise<{ ok: boolean; enabled: boolean }> {
    return this.post<{ ok: boolean; enabled: boolean }>("/v1/admin/system/kill-switch", { enabled, reason });
  }

  setMaintenanceMode(enabled: boolean): Promise<{ ok: boolean; enabled: boolean }> {
    return this.post<{ ok: boolean; enabled: boolean }>("/v1/admin/system/maintenance", { enabled });
  }

  listDlq(): Promise<{ items: DlqEntry[] }> {
    return this.request<{ items: DlqEntry[] }>("/v1/admin/system/dlq");
  }

  replayDlq(entryId: string): Promise<{ ok: boolean }> {
    return this.post<{ ok: boolean }>(`/v1/admin/system/dlq/${encodeURIComponent(entryId)}/replay`);
  }

  listAuditLogs(): Promise<{ items: AuditLogEntry[] }> {
    return this.request<{ items: AuditLogEntry[] }>("/v1/admin/audit");
  }

  listAnnouncements(): Promise<{ items: AnnouncementItem[] }> {
    return this.request<{ items: AnnouncementItem[] }>("/v1/admin/announcements");
  }

  createAnnouncement(payload: Omit<AnnouncementItem, "id" | "created_at">): Promise<AnnouncementItem> {
    return this.post<AnnouncementItem>("/v1/admin/announcements", payload);
  }
}

export const adminApi = new AdminApiClient();
