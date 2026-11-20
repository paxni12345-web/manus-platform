/**
 * Multi-file presigned upload hook with client-side validation, progress tracking, and retry.
 *
 * Purpose: Coordinate 3-step presigned uploads (requestUpload -> PUT -> completeUpload) for Composer & AttachmentPicker.
 * Constraints: Zero `any`, matches backend limits (50 MiB, 10 files, safe extensions), < 230 LOC.
 */

"use client";

import type { FileId, FileRef } from "@agent/contracts";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import type { Locale } from "@/i18n/config";
import { apiClient, type ApiClient } from "@/lib/api-client";
import { getFileExtension } from "@/lib/file-icons";
import { t } from "@/lib/i18n";
import { useUiStore } from "@/stores/ui-store";

export const MAX_UPLOAD_FILE_BYTES = 50 * 1024 * 1024;
export const MAX_ATTACHMENTS_PER_TASK = 10;

export const ALLOWED_UPLOAD_EXTENSIONS: readonly string[] = [
  "txt", "md", "csv", "tsv", "json", "yaml", "yml", "pdf", "docx",
  "xlsx", "pptx", "png", "jpg", "jpeg", "webp", "gif", "zip", "py", "sql", "html",
];
export const UPLOAD_ACCEPT_ATTR = ALLOWED_UPLOAD_EXTENSIONS.map((ext) => `.${ext}`).join(",");

const ALLOWED_EXT_SET = new Set(ALLOWED_UPLOAD_EXTENSIONS);
const BLOCKED_MIMES = new Set([
  "application/x-msdownload", "application/x-executable", "application/x-elf",
  "application/x-mach-binary", "application/x-ole-storage",
  "application/vnd.ms-word.document.macroenabled.12",
  "application/vnd.ms-excel.sheet.macroenabled.12",
  "application/vnd.ms-powerpoint.presentation.macroenabled.12",
]);

export type UploadStatus = "queued" | "uploading" | "completed" | "error";

export interface UploadItem {
  readonly localId: string;
  readonly file: File;
  readonly filename: string;
  readonly mime: string;
  readonly size: number;
  readonly status: UploadStatus;
  readonly progress: number;
  readonly fileId: FileId | null;
  readonly fileRef: FileRef | null;
  readonly error: string | null;
}

export interface PutUploadParams {
  readonly url: string;
  readonly file: File;
  readonly mime: string;
  readonly onProgress: (percent: number) => void;
  readonly signal: AbortSignal;
}

export type UploadTransport = (params: PutUploadParams) => Promise<void>;

export interface UseUploadsOptions {
  readonly maxFileBytes?: number;
  readonly maxFiles?: number;
  readonly locale?: Locale;
  readonly client?: Pick<ApiClient, "requestUpload" | "completeUpload">;
  readonly uploadToUrl?: UploadTransport;
}

export interface UseUploadsResult {
  readonly items: readonly UploadItem[];
  readonly errors: readonly string[];
  readonly isUploading: boolean;
  readonly uploadedFileIds: readonly FileId[];
  readonly addFiles: (files: FileList | readonly File[]) => Promise<void>;
  readonly retryUpload: (localId: string) => Promise<void>;
  readonly removeUpload: (localId: string) => void;
  readonly clearUploads: () => void;
  readonly dismissErrors: () => void;
}

/** Validate candidate files client-side against size, extension, MIME, and attachment count limits. */
export function validateUploadFiles(
  files: FileList | readonly File[],
  options: { readonly existingCount?: number; readonly maxFileBytes?: number; readonly maxFiles?: number; readonly locale?: Locale } = {},
): { readonly accepted: File[]; readonly errors: string[] } {
  const existingCount = options.existingCount ?? 0;
  const maxFileBytes = options.maxFileBytes ?? MAX_UPLOAD_FILE_BYTES;
  const maxFiles = options.maxFiles ?? MAX_ATTACHMENTS_PER_TASK;
  const locale = options.locale ?? "th";
  const accepted: File[] = [];
  const errors: string[] = [];

  for (const file of Array.from(files)) {
    const ext = getFileExtension(file.name);
    const mime = file.type?.trim().toLowerCase() ?? "";
    if (!ext || !ALLOWED_EXT_SET.has(ext) || BLOCKED_MIMES.has(mime) || file.size <= 0) {
      errors.push(t("chat.composer.unsupportedFile", locale, { name: file.name }));
    } else if (file.size > maxFileBytes) {
      errors.push(t("chat.composer.fileTooLarge", locale, { name: file.name }));
    } else if (existingCount + accepted.length >= maxFiles) {
      errors.push(`${file.name}: ${t("plurals.filesCount", locale, { count: maxFiles })}`);
    } else {
      accepted.push(file);
    }
  }
  return { accepted, errors };
}

async function computeSha256Hex(file: File): Promise<string | null> {
  if (typeof crypto === "undefined" || !crypto.subtle || typeof file.arrayBuffer !== "function") return null;
  try {
    const digest = await crypto.subtle.digest("SHA-256", await file.arrayBuffer());
    return Array.from(new Uint8Array(digest)).map((b) => b.toString(16).padStart(2, "0")).join("");
  } catch {
    return null;
  }
}

async function defaultPutUpload({ url, file, mime, onProgress, signal }: PutUploadParams): Promise<void> {
  if (typeof XMLHttpRequest === "undefined") {
    const res = await fetch(url, { method: "PUT", body: file, headers: { "Content-Type": mime }, signal });
    if (!res.ok) throw new Error(`Upload failed (${res.status})`);
    onProgress(100);
    return;
  }
  await new Promise<void>((resolve, reject) => {
    if (signal.aborted) { reject(new DOMException("Upload aborted", "AbortError")); return; }
    const xhr = new XMLHttpRequest();
    const onAbort = (): void => xhr.abort();
    const cleanup = (): void => signal.removeEventListener("abort", onAbort);
    signal.addEventListener("abort", onAbort, { once: true });
    xhr.upload.onprogress = (ev) => {
      if (ev.lengthComputable && ev.total > 0) onProgress(Math.min(100, Math.round((ev.loaded / ev.total) * 100)));
    };
    xhr.onload = () => { cleanup(); if (xhr.status >= 200 && xhr.status < 300) { onProgress(100); resolve(); } else reject(new Error(`Upload failed (${xhr.status})`)); };
    xhr.onerror = () => { cleanup(); reject(new Error("Network upload failed")); };
    xhr.onabort = () => { cleanup(); reject(new DOMException("Upload aborted", "AbortError")); };
    xhr.open("PUT", url, true);
    xhr.setRequestHeader("Content-Type", mime);
    xhr.send(file);
  });
}

/** Manage multi-file presigned uploads with progress tracking, abort, and retry support. */
export function useUploads(options: UseUploadsOptions = {}): UseUploadsResult {
  const storeLocale = useUiStore((s) => s.locale);
  const locale = options.locale ?? storeLocale;
  const maxFileBytes = options.maxFileBytes ?? MAX_UPLOAD_FILE_BYTES;
  const maxFiles = options.maxFiles ?? MAX_ATTACHMENTS_PER_TASK;
  const client = options.client ?? apiClient;
  const uploadToUrl = options.uploadToUrl ?? defaultPutUpload;

  const [items, setItems] = useState<readonly UploadItem[]>([]);
  const [errors, setErrors] = useState<readonly string[]>([]);
  const itemsRef = useRef<readonly UploadItem[]>([]);
  const controllersRef = useRef<Map<string, AbortController>>(new Map());
  const seqRef = useRef(0);

  const commitItems = useCallback((updater: (prev: readonly UploadItem[]) => readonly UploadItem[]) => {
    setItems((prev) => { const next = updater(prev); itemsRef.current = next; return next; });
  }, []);

  const executeUpload = useCallback(async (item: UploadItem) => {
    controllersRef.current.get(item.localId)?.abort();
    const controller = new AbortController();
    controllersRef.current.set(item.localId, controller);
    const patchItem = (patch: Partial<UploadItem>) =>
      commitItems((prev) => prev.map((it) => (it.localId === item.localId ? { ...it, ...patch } : it)));

    patchItem({ status: "uploading", progress: 0, error: null });
    try {
      const sha256 = item.size <= 10 * 1024 * 1024 ? await computeSha256Hex(item.file) : null;
      const presigned = await client.requestUpload({ filename: item.filename, mime: item.mime, size: item.size, sha256 });
      if (controller.signal.aborted) return;
      patchItem({ fileId: presigned.file_id });
      await uploadToUrl({ url: presigned.upload_url, file: item.file, mime: item.mime, signal: controller.signal, onProgress: (pct) => patchItem({ progress: pct }) });
      if (controller.signal.aborted) return;
      const fileRef = await client.completeUpload(presigned.file_id, { sha256 });
      if (controller.signal.aborted) return;
      patchItem({ status: "completed", progress: 100, fileId: presigned.file_id, fileRef, error: null });
    } catch (err) {
      if (controller.signal.aborted || (err instanceof DOMException && err.name === "AbortError")) return;
      patchItem({ status: "error", error: err instanceof Error && err.message ? err.message : t("common.unknownError", locale) });
    } finally {
      if (controllersRef.current.get(item.localId) === controller) controllersRef.current.delete(item.localId);
    }
  }, [client, commitItems, locale, uploadToUrl]);

  const addFiles = useCallback(async (files: FileList | readonly File[]) => {
    const result = validateUploadFiles(files, { existingCount: itemsRef.current.length, maxFileBytes, maxFiles, locale });
    if (result.errors.length > 0) setErrors(result.errors);
    if (result.accepted.length === 0) return;
    const created: UploadItem[] = result.accepted.map((file) => {
      seqRef.current += 1;
      return { localId: `upload-${seqRef.current}`, file, filename: file.name, mime: file.type?.trim() || "application/octet-stream", size: file.size, status: "queued", progress: 0, fileId: null, fileRef: null, error: null };
    });
    commitItems((prev) => [...prev, ...created]);
    await Promise.all(created.map((item) => executeUpload(item)));
  }, [commitItems, executeUpload, locale, maxFileBytes, maxFiles]);

  const retryUpload = useCallback(async (localId: string) => {
    const target = itemsRef.current.find((it) => it.localId === localId);
    if (target) await executeUpload(target);
  }, [executeUpload]);

  const removeUpload = useCallback((localId: string) => {
    controllersRef.current.get(localId)?.abort();
    controllersRef.current.delete(localId);
    commitItems((prev) => prev.filter((it) => it.localId !== localId));
  }, [commitItems]);

  const clearUploads = useCallback(() => {
    for (const ctrl of controllersRef.current.values()) ctrl.abort();
    controllersRef.current.clear();
    commitItems(() => []);
    setErrors([]);
  }, [commitItems]);

  const dismissErrors = useCallback(() => setErrors([]), []);
  useEffect(() => () => { for (const ctrl of controllersRef.current.values()) ctrl.abort(); controllersRef.current.clear(); }, []);

  const isUploading = useMemo(() => items.some((it) => it.status === "queued" || it.status === "uploading"), [items]);
  const uploadedFileIds = useMemo(
    () => items.filter((it) => it.status === "completed" && it.fileId !== null).map((it) => it.fileId as FileId),
    [items],
  );

  return { items, errors, isUploading, uploadedFileIds, addFiles, retryUpload, removeUpload, clearUploads, dismissErrors };
}
