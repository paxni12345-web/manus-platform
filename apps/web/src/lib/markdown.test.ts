/**
 * Unit tests for apps/web/src/lib/markdown.ts.
 *
 * Verifies GFM rendering, target="_blank" + rel="noopener noreferrer" link hardening,
 * and complete neutralization of XSS payloads (<script>, javascript:, onerror=, svg, iframe).
 */

import { describe, expect, it } from "vitest";

import { isSafeUrl, renderMarkdown, sanitizeHtml, stripMarkdown } from "@/lib/markdown";

describe("markdown sanitization and rendering", () => {
  it("renders standard GFM markdown and adds rel='noopener noreferrer' target='_blank' to links", () => {
    const html = renderMarkdown(
      "# Summary\n\n- **Done**: [OpenAI](https://example.com/report)\n\n`code`",
    );
    expect(html).toContain("<h1>Summary</h1>");
    expect(html).toContain("<strong>Done</strong>");
    expect(html).toContain("<code>code</code>");
    expect(html).toContain('href="https://example.com/report"');
    expect(html).toContain('target="_blank"');
    expect(html).toContain('rel="noopener noreferrer"');
  });

  it("strips script tags, iframes, and inline event handlers (onerror, onload, onclick)", () => {
    const payloads = [
      `<script>alert("xss")</script><p>safe</p>`,
      `<img src="https://example.com/a.png" onerror="alert(1)" />`,
      `<svg onload="alert(1)"><circle r="10" /></svg>`,
      `<iframe src="https://evil.example/embed"></iframe>`,
      `<div onclick="alert(1)" onmouseover="alert(2)">hover</div>`,
      `<a href="https://example.com" style="background:url(javascript:alert(1))">styled</a>`,
    ];

    for (const payload of payloads) {
      const sanitized = renderMarkdown(payload);
      expect(sanitized.toLowerCase()).not.toContain("<script");
      expect(sanitized.toLowerCase()).not.toContain("<iframe");
      expect(sanitized.toLowerCase()).not.toContain("<svg");
      expect(sanitized.toLowerCase()).not.toContain("onerror");
      expect(sanitized.toLowerCase()).not.toContain("onload");
      expect(sanitized.toLowerCase()).not.toContain("onclick");
      expect(sanitized.toLowerCase()).not.toContain("onmouseover");
      expect(sanitized.toLowerCase()).not.toContain("javascript:");
    }
  });

  it("blocks javascript:, vbscript:, data:, and obfuscated control-char URIs in markdown links", () => {
    const xssMarkdown = [
      "[bad1](javascript:alert(1))",
      "[bad2](JaVaScRiPt:alert(1))",
      "[bad3](vbscript:msgbox(1))",
      "[bad4](data:text/html,<script>alert(1)</script>)",
      `<a href="&#x6a;&#x61;vascript:alert(1)">encoded</a>`,
      `<a href="java\tscript:alert(1)">tabbed</a>`,
    ].join("\n");

    const html = renderMarkdown(xssMarkdown);
    expect(html.toLowerCase()).not.toContain("javascript:");
    expect(html.toLowerCase()).not.toContain("vbscript:");
    expect(html.toLowerCase()).not.toContain("data:text/html");
    expect(sanitizeHtml('<img src="javascript:alert(1)" alt="x">')).not.toContain("javascript:");
  });

  it("validates URLs strictly in isSafeUrl and strips markdown cleanly", () => {
    expect(isSafeUrl("https://manus.example/docs")).toBe(true);
    expect(isSafeUrl("http://localhost:3000/tasks")).toBe(true);
    expect(isSafeUrl("/tasks/01ABC")).toBe(true);
    expect(isSafeUrl("#section-1")).toBe(true);
    expect(isSafeUrl("//evil.example")).toBe(false);
    expect(isSafeUrl("javascript:alert(1)")).toBe(false);
    expect(isSafeUrl("java\nscript:alert(1)")).toBe(false);
    expect(isSafeUrl("data:text/html,xss")).toBe(false);

    expect(stripMarkdown("## Hello **World** [link](https://example.com)")).toBe(
      "Hello World link",
    );
  });
});
