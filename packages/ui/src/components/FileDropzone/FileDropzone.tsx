"use client";

import {
  useCallback,
  useRef,
  useState,
  type ChangeEvent,
  type DragEvent,
  type HTMLAttributes,
} from "react";
import { FileWarning, UploadCloud } from "lucide-react";
import { useStableId } from "../../utils/a11y";
import { cn } from "../../utils/cn";
import { focusRingClass } from "../../utils/focus";

export interface FileRejection {
  file: File;
  reason: "invalid-type" | "file-too-large";
  message: string;
}

export interface FileDropzoneProps extends Omit<HTMLAttributes<HTMLDivElement>, "onDrop"> {
  /** Allowed MIME types (e.g. "image/*", "application/pdf") or extensions (e.g. ".csv"). */
  accept?: string[];
  /** Maximum file size in bytes. */
  maxSizeBytes?: number;
  /** Allow selecting multiple files. */
  multiple?: boolean;
  /** Disable file selection and drag-and-drop. */
  disabled?: boolean;
  /** Primary dropzone prompt text. */
  label?: string;
  /** Supporting helper text (e.g. allowed formats and size limit). */
  description?: string;
  /** Called with valid accepted files. */
  onFilesAccepted?: (files: File[]) => void;
  /** Called with rejected files and their validation reasons. */
  onFilesRejected?: (rejections: FileRejection[]) => void;
}

function matchesAccept(file: File, accept?: string[]): boolean {
  if (!accept || accept.length === 0) return true;
  const fileName = file.name.toLowerCase();
  const mimeType = file.type.toLowerCase();

  return accept.some((pattern) => {
    const normalized = pattern.trim().toLowerCase();
    if (!normalized) return false;
    if (normalized.startsWith(".")) {
      return fileName.endsWith(normalized);
    }
    if (normalized.endsWith("/*")) {
      const prefix = normalized.slice(0, -1);
      return mimeType.startsWith(prefix);
    }
    return mimeType === normalized;
  });
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/**
 * Drag-and-drop and click-to-browse file uploader with MIME/extension and size validation.
 */
export function FileDropzone({
  accept,
  maxSizeBytes,
  multiple = true,
  disabled = false,
  label = "Drag and drop files here, or browse",
  description,
  onFilesAccepted,
  onFilesRejected,
  className,
  ...rest
}: FileDropzoneProps) {
  const inputId = useStableId("dropzone-input");
  const errorId = useStableId("dropzone-error");
  const inputRef = useRef<HTMLInputElement>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [rejections, setRejections] = useState<FileRejection[]>([]);

  const processFiles = useCallback(
    (fileList: FileList | File[] | null) => {
      if (!fileList || disabled) return;
      const incoming = Array.from(fileList);
      const candidates = multiple ? incoming : incoming.slice(0, 1);

      const accepted: File[] = [];
      const rejected: FileRejection[] = [];

      for (const file of candidates) {
        if (!matchesAccept(file, accept)) {
          rejected.push({
            file,
            reason: "invalid-type",
            message: `Invalid file type: ${file.name}`,
          });
          continue;
        }
        if (maxSizeBytes !== undefined && file.size > maxSizeBytes) {
          rejected.push({
            file,
            reason: "file-too-large",
            message: `${file.name} exceeds ${formatBytes(maxSizeBytes)} limit`,
          });
          continue;
        }
        accepted.push(file);
      }

      setRejections(rejected);
      if (accepted.length > 0) onFilesAccepted?.(accepted);
      if (rejected.length > 0) onFilesRejected?.(rejected);
    },
    [accept, disabled, maxSizeBytes, multiple, onFilesAccepted, onFilesRejected],
  );

  const handleDragOver = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    if (!disabled) setIsDragging(true);
  };

  const handleDragLeave = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(false);
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(false);
    processFiles(event.dataTransfer?.files ?? null);
  };

  const handleInputChange = (event: ChangeEvent<HTMLInputElement>) => {
    processFiles(event.target.files);
    event.target.value = "";
  };

  return (
    <div className={cn("space-y-2", className)} {...rest}>
      <div
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        className={cn(
          "flex flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed border-border bg-surface/60 px-6 py-8 text-center transition-colors duration-fast",
          isDragging && !disabled && "border-primary bg-primary/5",
          rejections.length > 0 && "border-danger/70",
          disabled && "cursor-not-allowed opacity-50",
        )}
      >
        <input
          ref={inputRef}
          id={inputId}
          type="file"
          accept={accept?.join(",")}
          multiple={multiple}
          disabled={disabled}
          onChange={handleInputChange}
          aria-label={label}
          aria-describedby={rejections.length > 0 ? errorId : undefined}
          className="sr-only"
        />
        <UploadCloud aria-hidden="true" className="h-8 w-8 text-text-muted" />
        <p className="break-words text-sm font-medium text-text">{label}</p>
        {description ? (
          <p className="break-words text-xs text-text-muted">{description}</p>
        ) : null}
        <button
          type="button"
          disabled={disabled}
          onClick={() => inputRef.current?.click()}
          className={cn(
            "mt-1 rounded-md border border-border bg-surface-elevated px-3 py-1.5 text-xs font-medium text-text hover:bg-surface disabled:pointer-events-none",
            focusRingClass,
          )}
        >
          Browse files
        </button>
      </div>

      {rejections.length > 0 ? (
        <ul
          id={errorId}
          role="alert"
          className="space-y-1 rounded-md border border-danger/40 bg-danger/5 px-3 py-2 text-xs text-danger"
        >
          {rejections.map((item, idx) => (
            <li key={`${item.file.name}-${idx}`} className="flex items-center gap-1.5">
              <FileWarning aria-hidden="true" className="h-3.5 w-3.5 shrink-0" />
              <span className="break-words">{item.message}</span>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
