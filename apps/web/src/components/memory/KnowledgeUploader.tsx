/**
 * Knowledge document uploader with client-side file type and size validation.
 *
 * Purpose: Validate allowed document formats and size limits before reading and uploading.
 */

"use client";

import { Upload } from "lucide-react";
import { useId, useRef, useState, type ChangeEvent, type FormEvent } from "react";

import { Button } from "@/components/ui/Button";
import type { UploadKnowledgeDocInput } from "@/hooks/use-knowledge";
import type { Locale } from "@/i18n/config";

export const DEFAULT_MAX_FILE_BYTES = 5 * 1024 * 1024;
const ALLOWED_EXTENSIONS = [".txt", ".md", ".csv", ".json", ".pdf"] as const;
const ALLOWED_MIMES = new Set([
  "text/plain",
  "text/markdown",
  "text/csv",
  "application/json",
  "application/pdf",
]);

export interface KnowledgeUploaderProps {
  readonly onUpload: (input: UploadKnowledgeDocInput) => Promise<void> | void;
  readonly isUploading?: boolean;
  readonly maxSizeBytes?: number;
  readonly locale?: Locale;
}

function isAllowedFile(file: File): boolean {
  if (file.type && ALLOWED_MIMES.has(file.type)) return true;
  const lower = file.name.toLowerCase();
  return ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext));
}

/** Form component for selecting, validating, and uploading knowledge base documents. */
export function KnowledgeUploader({
  onUpload,
  isUploading = false,
  maxSizeBytes = DEFAULT_MAX_FILE_BYTES,
  locale = "th",
}: KnowledgeUploaderProps) {
  const isTh = locale === "th";
  const fileInputId = useId();
  const titleInputId = useId();
  const fileRef = useRef<HTMLInputElement>(null);

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [error, setError] = useState<string | null>(null);

  const handleFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0] ?? null;
    setError(null);
    if (!file) {
      setSelectedFile(null);
      return;
    }
    if (!isAllowedFile(file)) {
      setSelectedFile(null);
      setError(
        isTh
          ? "รองรับเฉพาะไฟล์ .txt, .md, .csv, .json, .pdf เท่านั้น"
          : "Unsupported file type. Allowed: .txt, .md, .csv, .json, .pdf",
      );
      return;
    }
    if (file.size > maxSizeBytes) {
      setSelectedFile(null);
      const maxMb = (maxSizeBytes / (1024 * 1024)).toFixed(1);
      setError(
        isTh
          ? `ขนาดไฟล์เกินขีดจำกัด (${maxMb} MB)`
          : `File size exceeds the ${maxMb} MB limit.`,
      );
      return;
    }
    setSelectedFile(file);
    if (!title.trim()) {
      setTitle(file.name.replace(/\.[^.]+$/, ""));
    }
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedFile) {
      setError(isTh ? "กรุณาเลือกไฟล์ที่ถูกต้อง" : "Please select a valid file.");
      return;
    }
    setError(null);
    const content = await selectedFile.text();
    await onUpload({
      title: title.trim() || selectedFile.name,
      filename: selectedFile.name,
      mime: selectedFile.type || "text/plain",
      content,
    });
    setSelectedFile(null);
    setTitle("");
    if (fileRef.current) fileRef.current.value = "";
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="space-y-4 rounded-xl border border-border bg-surface p-5"
    >
      <div className="space-y-1.5">
        <label htmlFor={fileInputId} className="block text-sm font-medium text-text">
          {isTh ? "เลือกไฟล์เอกสาร" : "Select document"}
        </label>
        <input
          ref={fileRef}
          id={fileInputId}
          type="file"
          accept={ALLOWED_EXTENSIONS.join(",")}
          onChange={handleFileChange}
          className="block w-full text-sm text-text-muted file:mr-3 file:rounded-md file:border file:border-border file:bg-surface-elevated file:px-3 file:py-1.5 file:text-xs file:font-medium file:text-text hover:file:bg-border/50"
        />
      </div>

      <div className="space-y-1.5">
        <label htmlFor={titleInputId} className="block text-sm font-medium text-text">
          {isTh ? "ชื่อเอกสาร (ไม่บังคับ)" : "Document title (optional)"}
        </label>
        <input
          id={titleInputId}
          type="text"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder={isTh ? "ตั้งชื่อเอกสาร..." : "Enter document title..."}
          className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
        />
      </div>

      {error && (
        <p role="alert" className="text-xs text-danger">
          {error}
        </p>
      )}

      <Button
        type="submit"
        loading={isUploading}
        disabled={!selectedFile}
        leftIcon={<Upload className="h-4 w-4" />}
      >
        {isTh ? "อัปโหลดเอกสาร" : "Upload document"}
      </Button>
    </form>
  );
}
