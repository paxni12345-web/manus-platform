/**
 * Deep-link and push notification payload parser.
 *
 * Security: Validates resource IDs and rejects path traversal or malformed URIs without throwing.
 */

export type DeepLinkTarget =
  | { readonly route: "/task/[id]"; readonly params: { readonly id: string } }
  | { readonly route: "/approval/[id]"; readonly params: { readonly id: string; readonly taskId?: string } }
  | { readonly route: "/new"; readonly params: { readonly prompt?: string } }
  | { readonly route: "/(tabs)/tasks" };

const SAFE_ID_RE = /^[A-Za-z0-9_-]{1,128}$/;

function isSafeId(value: unknown): value is string {
  return typeof value === "string" && SAFE_ID_RE.test(value);
}

/** Parse a manus:// or https:// URL into a typed Expo Router target, or null if invalid. */
export function parseDeepLinkUrl(rawUrl: string | null | undefined): DeepLinkTarget | null {
  if (!rawUrl || typeof rawUrl !== "string") return null;
  const trimmed = rawUrl.trim();
  if (!trimmed || trimmed.length > 2048) return null;
  if (trimmed.includes("..") || trimmed.includes("\\") || /%2e%2e/i.test(trimmed)) return null;

  try {
    const parsed = new URL(trimmed);
    const protocol = parsed.protocol.toLowerCase();
    if (protocol !== "manus:" && protocol !== "https:" && protocol !== "http:") {
      return null;
    }

    // For custom scheme manus://task/123, host is "task" and pathname is "/123".
    // For https://app.manus.ai/task/123, pathname is "/task/123".
    const rawSegments =
      protocol === "manus:"
        ? [parsed.hostname, ...parsed.pathname.split("/")].filter(Boolean)
        : parsed.pathname.split("/").filter(Boolean);

    const [head, second] = rawSegments;
    if ((head === "task" || head === "tasks") && isSafeId(second)) {
      return { route: "/task/[id]", params: { id: second } };
    }
    if ((head === "approval" || head === "approvals") && isSafeId(second)) {
      const taskId = parsed.searchParams.get("taskId");
      return {
        route: "/approval/[id]",
        params: isSafeId(taskId) ? { id: second, taskId } : { id: second },
      };
    }
    if (head === "new") {
      const prompt = parsed.searchParams.get("prompt");
      return { route: "/new", params: prompt ? { prompt: prompt.slice(0, 1000) } : {} };
    }
    if (head === "tasks" && !second) {
      return { route: "/(tabs)/tasks" };
    }
    return null;
  } catch {
    return null;
  }
}

/** Parse an incoming push notification data object into a DeepLinkTarget. */
export function parsePushNotificationData(
  data: Record<string, unknown> | null | undefined,
): DeepLinkTarget | null {
  if (!data || typeof data !== "object") return null;

  if (typeof data.url === "string") {
    const fromUrl = parseDeepLinkUrl(data.url);
    if (fromUrl) return fromUrl;
  }

  const approvalId = data.approvalId ?? data.approval_id;
  const taskId = data.taskId ?? data.task_id;

  if (data.type === "approval" || isSafeId(approvalId)) {
    if (isSafeId(approvalId)) {
      return {
        route: "/approval/[id]",
        params: isSafeId(taskId) ? { id: approvalId, taskId } : { id: approvalId },
      };
    }
  }

  if (isSafeId(taskId)) {
    return { route: "/task/[id]", params: { id: taskId } };
  }

  return null;
}
