/**
 * File extension and MIME-type mapping to Lucide icons, viewer modes, and syntax languages.
 *
 * Purpose: Drive consistent icons and viewers in FileTree, FileViewer, DeliverableCard, and AttachmentPicker.
 */

import {
  File,
  FileArchive,
  FileAudio,
  FileCode2,
  FileImage,
  FileJson,
  FileSpreadsheet,
  FileText,
  FileVideo,
  Globe,
  Presentation,
  Terminal,
  type LucideIcon,
} from "lucide-react";

export type FileCategory =
  | "code"
  | "markdown"
  | "document"
  | "spreadsheet"
  | "presentation"
  | "pdf"
  | "image"
  | "video"
  | "audio"
  | "archive"
  | "data"
  | "web"
  | "terminal"
  | "unknown";

export type ViewerKind = "markdown" | "code" | "pdf" | "image" | "text" | "binary";

export interface FileIconInfo {
  readonly category: FileCategory;
  readonly icon: LucideIcon;
  readonly colorClass: string;
  readonly viewerKind: ViewerKind;
  readonly language?: string;
}

const CODE_LANGUAGES: Readonly<Record<string, string>> = {
  ts: "typescript",
  tsx: "tsx",
  js: "javascript",
  jsx: "jsx",
  mjs: "javascript",
  cjs: "javascript",
  py: "python",
  go: "go",
  rs: "rust",
  java: "java",
  c: "c",
  cpp: "cpp",
  h: "c",
  rb: "ruby",
  php: "php",
  sql: "sql",
  yaml: "yaml",
  yml: "yaml",
  toml: "toml",
  xml: "xml",
};

const EXT_MAP: Readonly<Record<string, FileIconInfo>> = {
  md: { category: "markdown", icon: FileText, colorClass: "text-sky-600 dark:text-sky-400", viewerKind: "markdown", language: "markdown" },
  mdx: { category: "markdown", icon: FileText, colorClass: "text-sky-600 dark:text-sky-400", viewerKind: "markdown", language: "mdx" },
  json: { category: "data", icon: FileJson, colorClass: "text-amber-600 dark:text-amber-400", viewerKind: "code", language: "json" },
  jsonl: { category: "data", icon: FileJson, colorClass: "text-amber-600 dark:text-amber-400", viewerKind: "code", language: "json" },
  html: { category: "web", icon: Globe, colorClass: "text-orange-600 dark:text-orange-400", viewerKind: "code", language: "html" },
  htm: { category: "web", icon: Globe, colorClass: "text-orange-600 dark:text-orange-400", viewerKind: "code", language: "html" },
  css: { category: "web", icon: FileCode2, colorClass: "text-blue-600 dark:text-blue-400", viewerKind: "code", language: "css" },
  scss: { category: "web", icon: FileCode2, colorClass: "text-pink-600 dark:text-pink-400", viewerKind: "code", language: "scss" },
  sh: { category: "terminal", icon: Terminal, colorClass: "text-emerald-600 dark:text-emerald-400", viewerKind: "code", language: "bash" },
  bash: { category: "terminal", icon: Terminal, colorClass: "text-emerald-600 dark:text-emerald-400", viewerKind: "code", language: "bash" },
  zsh: { category: "terminal", icon: Terminal, colorClass: "text-emerald-600 dark:text-emerald-400", viewerKind: "code", language: "bash" },
  csv: { category: "spreadsheet", icon: FileSpreadsheet, colorClass: "text-green-600 dark:text-green-400", viewerKind: "text", language: "csv" },
  tsv: { category: "spreadsheet", icon: FileSpreadsheet, colorClass: "text-green-600 dark:text-green-400", viewerKind: "text" },
  xlsx: { category: "spreadsheet", icon: FileSpreadsheet, colorClass: "text-green-600 dark:text-green-400", viewerKind: "binary" },
  xls: { category: "spreadsheet", icon: FileSpreadsheet, colorClass: "text-green-600 dark:text-green-400", viewerKind: "binary" },
  pptx: { category: "presentation", icon: Presentation, colorClass: "text-amber-600 dark:text-amber-400", viewerKind: "binary" },
  ppt: { category: "presentation", icon: Presentation, colorClass: "text-amber-600 dark:text-amber-400", viewerKind: "binary" },
  docx: { category: "document", icon: FileText, colorClass: "text-blue-600 dark:text-blue-400", viewerKind: "binary" },
  doc: { category: "document", icon: FileText, colorClass: "text-blue-600 dark:text-blue-400", viewerKind: "binary" },
  pdf: { category: "pdf", icon: FileText, colorClass: "text-red-600 dark:text-red-400", viewerKind: "pdf" },
  png: { category: "image", icon: FileImage, colorClass: "text-purple-600 dark:text-purple-400", viewerKind: "image" },
  jpg: { category: "image", icon: FileImage, colorClass: "text-purple-600 dark:text-purple-400", viewerKind: "image" },
  jpeg: { category: "image", icon: FileImage, colorClass: "text-purple-600 dark:text-purple-400", viewerKind: "image" },
  gif: { category: "image", icon: FileImage, colorClass: "text-purple-600 dark:text-purple-400", viewerKind: "image" },
  webp: { category: "image", icon: FileImage, colorClass: "text-purple-600 dark:text-purple-400", viewerKind: "image" },
  svg: { category: "image", icon: FileImage, colorClass: "text-purple-600 dark:text-purple-400", viewerKind: "image" },
  mp4: { category: "video", icon: FileVideo, colorClass: "text-indigo-600 dark:text-indigo-400", viewerKind: "binary" },
  webm: { category: "video", icon: FileVideo, colorClass: "text-indigo-600 dark:text-indigo-400", viewerKind: "binary" },
  mp3: { category: "audio", icon: FileAudio, colorClass: "text-teal-600 dark:text-teal-400", viewerKind: "binary" },
  wav: { category: "audio", icon: FileAudio, colorClass: "text-teal-600 dark:text-teal-400", viewerKind: "binary" },
  zip: { category: "archive", icon: FileArchive, colorClass: "text-slate-600 dark:text-slate-400", viewerKind: "binary" },
  tar: { category: "archive", icon: FileArchive, colorClass: "text-slate-600 dark:text-slate-400", viewerKind: "binary" },
  gz: { category: "archive", icon: FileArchive, colorClass: "text-slate-600 dark:text-slate-400", viewerKind: "binary" },
  zst: { category: "archive", icon: FileArchive, colorClass: "text-slate-600 dark:text-slate-400", viewerKind: "binary" },
  txt: { category: "document", icon: FileText, colorClass: "text-slate-600 dark:text-slate-400", viewerKind: "text" },
  log: { category: "terminal", icon: FileText, colorClass: "text-slate-600 dark:text-slate-400", viewerKind: "text" },
};

const DEFAULT_FILE_INFO: FileIconInfo = {
  category: "unknown",
  icon: File,
  colorClass: "text-slate-500 dark:text-slate-400",
  viewerKind: "binary",
};

/** Extract lowercase extension without leading dot from a file name or workspace path. */
export function getFileExtension(filenameOrPath: string): string {
  const base = filenameOrPath.trim().split("/").pop() ?? "";
  const dotIdx = base.lastIndexOf(".");
  if (dotIdx <= 0 || dotIdx === base.length - 1) {
    return "";
  }
  return base.slice(dotIdx + 1).toLowerCase();
}

/** Resolve icon component, color class, viewer kind, and syntax language for a path/MIME. */
export function getFileIconInfo(filenameOrPath: string, mime?: string): FileIconInfo {
  const base = (filenameOrPath.trim().split("/").pop() ?? "").toLowerCase();
  if (base === "dockerfile" || base === "makefile") {
    return {
      category: "code",
      icon: FileCode2,
      colorClass: "text-cyan-600 dark:text-cyan-400",
      viewerKind: "code",
      language: base === "dockerfile" ? "dockerfile" : "makefile",
    };
  }

  const ext = getFileExtension(base);
  const codeLang = CODE_LANGUAGES[ext];
  if (codeLang) {
    return {
      category: "code",
      icon: FileCode2,
      colorClass: "text-cyan-600 dark:text-cyan-400",
      viewerKind: "code",
      language: codeLang,
    };
  }

  const mapped = EXT_MAP[ext];
  if (mapped) {
    return mapped;
  }

  if (mime) {
    const normalized = mime.toLowerCase();
    if (normalized === "application/pdf") {
      return EXT_MAP.pdf as FileIconInfo;
    }
    if (normalized.startsWith("image/")) {
      return EXT_MAP.png as FileIconInfo;
    }
    if (normalized.startsWith("text/")) {
      return EXT_MAP.txt as FileIconInfo;
    }
  }

  return DEFAULT_FILE_INFO;
}

/** Return Shiki syntax highlighting language identifier or "plaintext" fallback. */
export function getLanguageForFile(filenameOrPath: string): string {
  return getFileIconInfo(filenameOrPath).language ?? "plaintext";
}
