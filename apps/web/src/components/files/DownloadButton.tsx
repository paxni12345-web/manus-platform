/**
 * Signed-URL artifact download button refreshing expired links transparently.
 *
 * Purpose: Fetch or reuse valid SignedUrls from ApiClient, trigger browser download, and auto-refresh on expiry.
 * Constraints: Zero `any`, accessible loading/error feedback, < 150 LOC.
 */

"use client";

import type { FileId, SignedUrl } from "@agent/contracts";
import { clsx } from "clsx";
import { Download } from "lucide-react";
import { useState } from "react";

import { Button, type ButtonSize, type ButtonVariant } from "@/components/ui/Button";
import type { Locale } from "@/i18n/config";
import { apiClient } from "@/lib/api-client";
import { t } from "@/lib/i18n";
import { useUiStore } from "@/stores/ui-store";

const DEFAULT_EXPIRY_BUFFER_MS = 5_000;

export interface DownloadButtonProps {
  readonly fileId?: FileId;
  readonly filename?: string;
  readonly signedUrl?: SignedUrl | null;
  readonly fetchSignedUrl?: (fileId: string) => Promise<SignedUrl>;
  readonly onDownload?: (url: string, filename?: string) => void;
  readonly expiryBufferMs?: number;
  readonly locale?: Locale;
  readonly variant?: ButtonVariant;
  readonly size?: ButtonSize;
  readonly label?: string;
  readonly disabled?: boolean;
  readonly className?: string;
}

/** Determine whether a cached SignedUrl is missing, unparseable, or expiring within bufferMs. */
export function isSignedUrlExpired(
  signedUrl: SignedUrl | null | undefined,
  nowMs: number = Date.now(),
  bufferMs: number = DEFAULT_EXPIRY_BUFFER_MS,
): boolean {
  if (!signedUrl?.url) return true;
  const expiresAtMs = Date.parse(signedUrl.expires_at);
  if (!Number.isFinite(expiresAtMs)) return true;
  return expiresAtMs <= nowMs + Math.max(0, bufferMs);
}

function triggerBrowserDownload(url: string, filename?: string): void {
  if (typeof document === "undefined") return;
  const anchor = document.createElement("a");
  anchor.href = url;
  if (filename) anchor.download = filename;
  anchor.rel = "noopener noreferrer";
  anchor.target = "_blank";
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);
}

/** Button requesting or reusing a SignedUrl to download deliverables, auto-refreshing expired links. */
export function DownloadButton({
  fileId,
  filename,
  signedUrl: initialSignedUrl = null,
  fetchSignedUrl,
  onDownload,
  expiryBufferMs = DEFAULT_EXPIRY_BUFFER_MS,
  locale: localeProp,
  variant = "outline",
  size = "sm",
  label,
  disabled = false,
  className,
}: DownloadButtonProps) {
  const storeLocale = useUiStore((state) => state.locale);
  const locale = localeProp ?? storeLocale;

  const [cachedUrl, setCachedUrl] = useState<SignedUrl | null>(initialSignedUrl);
  const [status, setStatus] = useState<"idle" | "fetching" | "refreshing">("idle");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const resolveFetcher = fetchSignedUrl ?? ((id: string) => apiClient.getFileSignedUrl(id));
  const resolveDownload = onDownload ?? triggerBrowserDownload;

  const activeCandidate =
    initialSignedUrl && !isSignedUrlExpired(initialSignedUrl, Date.now(), expiryBufferMs)
      ? initialSignedUrl
      : cachedUrl;

  const handleClick = async (): Promise<void> => {
    if (disabled || status !== "idle") return;
    setErrorMsg(null);

    try {
      let target = activeCandidate;
      if (isSignedUrlExpired(target, Date.now(), expiryBufferMs)) {
        if (!fileId) {
          throw new Error(t("common.unknownError", locale));
        }
        setStatus(target ? "refreshing" : "fetching");
        const fresh = await resolveFetcher(fileId);
        setCachedUrl(fresh);
        target = fresh;
      }
      if (target?.url) {
        resolveDownload(target.url, filename);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : t("common.unknownError", locale));
    } finally {
      setStatus("idle");
    }
  };

  const buttonText =
    status === "refreshing"
      ? t("chat.deliverables.expiredRefresh", locale)
      : status === "fetching"
        ? t("chat.deliverables.downloading", locale)
        : (label ?? t("chat.deliverables.download", locale));

  return (
    <div className={clsx("inline-flex flex-col items-start gap-1", className)}>
      <Button
        type="button"
        variant={variant}
        size={size}
        disabled={disabled || (!fileId && isSignedUrlExpired(activeCandidate, Date.now(), expiryBufferMs))}
        loading={status !== "idle"}
        leftIcon={<Download className="h-3.5 w-3.5" />}
        onClick={() => void handleClick()}
      >
        {buttonText}
      </Button>
      {errorMsg && (
        <span role="alert" className="text-xs text-danger">
          {errorMsg}
        </span>
      )}
    </div>
  );
}
