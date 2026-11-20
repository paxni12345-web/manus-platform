/**
 * Safe Markdown renderer with DOMPurify HTML sanitization and link hardening.
 *
 * Purpose: Convert agent/user Markdown into sanitized HTML for MessageItem and MarkdownViewer.
 * Security (R14): Strips <script>, inline event handlers, dangerous tags, and javascript:/data:/vbscript: URIs;
 * enforces target="_blank" and rel="noopener noreferrer" on links.
 */

import createDOMPurify from "dompurify";
import { marked } from "marked";

const SAFE_EXTERNAL_SCHEMES = new Set(["http:", "https:", "mailto:", "tel:"]);

const FORBIDDEN_TAGS = [
  "script",
  "style",
  "iframe",
  "object",
  "embed",
  "form",
  "input",
  "button",
  "textarea",
  "select",
  "svg",
  "math",
  "meta",
  "link",
  "base",
];

const FORBIDDEN_ATTR = [
  "onerror",
  "onload",
  "onclick",
  "onmouseover",
  "onfocus",
  "onblur",
  "onchange",
  "onsubmit",
  "style",
  "srcdoc",
];

const ALLOWED_TAGS = [
  "p",
  "br",
  "strong",
  "b",
  "em",
  "i",
  "u",
  "s",
  "del",
  "code",
  "pre",
  "blockquote",
  "ul",
  "ol",
  "li",
  "h1",
  "h2",
  "h3",
  "h4",
  "h5",
  "h6",
  "hr",
  "a",
  "img",
  "table",
  "thead",
  "tbody",
  "tr",
  "th",
  "td",
  "sup",
  "sub",
  "span",
  "div",
];

const ALLOWED_ATTR = ["href", "title", "alt", "src", "target", "rel", "class", "colspan", "rowspan", "align"];

/** Strip ASCII control chars and whitespace before inspecting URL protocol. */
function normalizeUrlForCheck(raw: string): string {
  let out = "";
  for (const ch of raw.trim()) {
    const code = ch.charCodeAt(0);
    if (code > 0x20 && code !== 0x7f) {
      out += ch;
    }
  }
  return out;
}

/** Validate that a link or image URI uses an allowlisted safe scheme or relative path. */
export function isSafeUrl(rawUrl: string): boolean {
  const cleaned = normalizeUrlForCheck(rawUrl);
  if (!cleaned) {
    return false;
  }
  if (cleaned.startsWith("#")) {
    return true;
  }
  if (cleaned.startsWith("/") && !cleaned.startsWith("//")) {
    return true;
  }
  try {
    const parsed = new URL(cleaned);
    return SAFE_EXTERNAL_SCHEMES.has(parsed.protocol.toLowerCase());
  } catch {
    return false;
  }
}

function escapeHtml(raw: string): string {
  return raw
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function getSanitizer(): ReturnType<typeof createDOMPurify> | null {
  if (typeof window === "undefined") {
    return null;
  }
  const instance = createDOMPurify(window);
  instance.addHook("afterSanitizeAttributes", (node) => {
    if (node.tagName === "A") {
      const href = node.getAttribute("href");
      if (!href || !isSafeUrl(href)) {
        node.removeAttribute("href");
        node.removeAttribute("target");
        node.removeAttribute("rel");
      } else if (!href.trim().startsWith("#")) {
        node.setAttribute("target", "_blank");
        node.setAttribute("rel", "noopener noreferrer");
      }
    } else if (node.tagName === "IMG") {
      const src = node.getAttribute("src");
      if (!src || !isSafeUrl(src)) {
        node.removeAttribute("src");
      }
    }
  });
  return instance;
}

/** Sanitize an arbitrary HTML fragment using DOMPurify allowlists and safe link hooks. */
export function sanitizeHtml(html: string): string {
  const purifier = getSanitizer();
  if (!purifier) {
    return escapeHtml(html);
  }
  return purifier.sanitize(html, {
    ALLOWED_TAGS,
    ALLOWED_ATTR,
    FORBID_TAGS: FORBIDDEN_TAGS,
    FORBID_ATTR: FORBIDDEN_ATTR,
    ALLOW_DATA_ATTR: false,
    ALLOW_UNKNOWN_PROTOCOLS: false,
  });
}

/** Render Markdown text to sanitized HTML with hardened external links. */
export function renderMarkdown(source: string): string {
  if (!source) {
    return "";
  }
  const rawHtml = marked.parse(source, {
    async: false,
    gfm: true,
    breaks: true,
  });
  return sanitizeHtml(rawHtml);
}

/** Strip Markdown syntax into concise plain text for previews and aria labels. */
export function stripMarkdown(source: string): string {
  return source
    .replace(/```[\s\S]*?```/g, " ")
    .replace(/`([^`]+)`/g, "$1")
    .replace(/!\[([^\]]*)\]\([^)]+\)/g, "$1")
    .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
    .replace(/[#>*_~-]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}
