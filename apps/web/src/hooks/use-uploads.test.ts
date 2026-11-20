/**
 * Unit tests for useUploads verifying validation, progress tracking, failure state, and retry flow.
 *
 * Purpose: Confirm multi-file presigned upload lifecycle, error handling, retry recovery, and abort cleanup.
 */

import type { FileRef, PresignedUploadResponse } from "@agent/contracts";
import { act, renderHook } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { useUploads, validateUploadFiles } from "./use-uploads";

function makeFile(name: string, content = "hello", type = "text/plain"): File {
  return new File([content], name, { type });
}

function makePresigned(fileId: string): PresignedUploadResponse {
  return {
    file_id: fileId,
    upload_url: `https://s3.local/upload/${fileId}`,
    storage_key: `uploads/${fileId}`,
    expires_at: "2026-11-14T12:00:00Z",
  };
}

function makeFileRef(fileId: string, path: string, size: number): FileRef {
  return {
    id: fileId,
    task_id: "01JTASK01",
    path,
    mime: "text/plain",
    size,
    storage_key: `uploads/${fileId}`,
    is_deliverable: false,
  };
}

describe("useUploads", () => {
  it("validates oversized files, disallowed extensions, and max file count", () => {
    const small = makeFile("notes.md", "ok", "text/markdown");
    const huge = new File([new Uint8Array(2048)], "huge.csv", { type: "text/csv" });
    const exe = makeFile("virus.exe", "MZ", "application/x-msdownload");
    const extra = makeFile("extra.txt", "more", "text/plain");

    const res = validateUploadFiles([small, huge, exe, extra], {
      existingCount: 0,
      maxFileBytes: 1024,
      maxFiles: 1,
      locale: "en",
    });

    expect(res.accepted).toHaveLength(1);
    expect(res.accepted[0]?.name).toBe("notes.md");
    expect(res.errors).toEqual([
      "File huge.csv exceeds the maximum size limit",
      "Unsupported file type for virus.exe",
      "extra.txt: 1 file",
    ]);
  });

  it("uploads multiple files, tracks progress, and marks them completed", async () => {
    const requestUpload = vi
      .fn()
      .mockResolvedValueOnce(makePresigned("01JFILE01"))
      .mockResolvedValueOnce(makePresigned("01JFILE02"));
    const completeUpload = vi
      .fn()
      .mockResolvedValueOnce(makeFileRef("01JFILE01", "a.txt", 5))
      .mockResolvedValueOnce(makeFileRef("01JFILE02", "b.csv", 5));
    const uploadToUrl = vi.fn(async ({ onProgress }) => {
      onProgress(40);
      onProgress(100);
    });

    const { result } = renderHook(() =>
      useUploads({
        locale: "en",
        client: { requestUpload, completeUpload },
        uploadToUrl,
      }),
    );

    await act(async () => {
      await result.current.addFiles([makeFile("a.txt"), makeFile("b.csv", "1,2,3", "text/csv")]);
    });

    expect(requestUpload).toHaveBeenCalledTimes(2);
    expect(uploadToUrl).toHaveBeenCalledTimes(2);
    expect(completeUpload).toHaveBeenCalledTimes(2);
    expect(result.current.isUploading).toBe(false);
    expect(result.current.uploadedFileIds).toEqual(["01JFILE01", "01JFILE02"]);
    expect(result.current.items.every((item) => item.status === "completed" && item.progress === 100)).toBe(true);
  });

  it("captures upload errors and succeeds when retried via retryUpload", async () => {
    const requestUpload = vi
      .fn()
      .mockResolvedValueOnce(makePresigned("01JFILE99"))
      .mockResolvedValueOnce(makePresigned("01JFILE99"));
    const completeUpload = vi
      .fn()
      .mockResolvedValueOnce(makeFileRef("01JFILE99", "report.pdf", 4));
    const uploadToUrl = vi
      .fn()
      .mockRejectedValueOnce(new Error("S3 PUT 503"))
      .mockImplementationOnce(async ({ onProgress }) => {
        onProgress(100);
      });

    const { result } = renderHook(() =>
      useUploads({
        locale: "en",
        client: { requestUpload, completeUpload },
        uploadToUrl,
      }),
    );

    await act(async () => {
      await result.current.addFiles([makeFile("report.pdf", "%PDF", "application/pdf")]);
    });

    expect(result.current.items).toHaveLength(1);
    const failedItem = result.current.items[0];
    expect(failedItem?.status).toBe("error");
    expect(failedItem?.error).toBe("S3 PUT 503");
    expect(result.current.uploadedFileIds).toEqual([]);

    await act(async () => {
      await result.current.retryUpload(failedItem!.localId);
    });

    expect(result.current.items[0]?.status).toBe("completed");
    expect(result.current.items[0]?.error).toBeNull();
    expect(result.current.uploadedFileIds).toEqual(["01JFILE99"]);
  });

  it("aborts in-flight upload when removed and clears all items", async () => {
    let capturedSignal: AbortSignal | undefined;
    const requestUpload = vi.fn().mockResolvedValue(makePresigned("01JFILE03"));
    const completeUpload = vi.fn();
    const uploadToUrl = vi.fn(
      ({ signal }: { signal: AbortSignal }) =>
        new Promise<void>((_resolve, reject) => {
          capturedSignal = signal;
          signal.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")));
        }),
    );

    const { result } = renderHook(() =>
      useUploads({ locale: "en", client: { requestUpload, completeUpload }, uploadToUrl }),
    );

    act(() => {
      void result.current.addFiles([makeFile("pending.txt")]);
    });

    await vi.waitFor(() => {
      expect(result.current.items).toHaveLength(1);
      expect(capturedSignal).toBeDefined();
    });

    const localId = result.current.items[0]!.localId;
    act(() => {
      result.current.removeUpload(localId);
    });

    expect(capturedSignal?.aborted).toBe(true);
    expect(result.current.items).toHaveLength(0);
    expect(completeUpload).not.toHaveBeenCalled();
  });
});
