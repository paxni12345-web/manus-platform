/**
 * Tests for HarViewer verifying Authorization, Cookie, and Set-Cookie header redaction.
 */

import "@testing-library/jest-dom/vitest";

import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { HarViewer, REDACTED_VALUE, redactHarHeaders, type HarEntry } from "@/components/computer/HarViewer";

const ENTRIES: readonly HarEntry[] = [
  {
    id: "req-1",
    method: "GET",
    url: "https://api.example.com/v1/me",
    status: 200,
    timeMs: 42,
    requestHeaders: [
      { name: "Authorization", value: "Bearer secret-jwt-token" },
      { name: "Cookie", value: "session_id=abc123" },
      { name: "Accept", value: "application/json" },
    ],
    responseHeaders: [
      { name: "Set-Cookie", value: "refresh=xyz; HttpOnly" },
      { name: "Content-Type", value: "application/json" },
    ],
  },
];

describe("HarViewer", () => {
  afterEach(() => {
    cleanup();
  });

  it("redacts Authorization, Cookie, and Set-Cookie headers in the UI", () => {
    render(<HarViewer entries={ENTRIES} />);

    expect(screen.queryByText(/secret-jwt-token/)).not.toBeInTheDocument();
    expect(screen.queryByText(/session_id=abc123/)).not.toBeInTheDocument();
    expect(screen.queryByText(/refresh=xyz/)).not.toBeInTheDocument();

    expect(screen.getAllByText(REDACTED_VALUE)).toHaveLength(3);
    expect(screen.getAllByText("application/json")).toHaveLength(2);
  });

  it("redactHarHeaders handles mixed-case header names", () => {
    const redacted = redactHarHeaders([
      { name: "authorization", value: "Basic 123" },
      { name: "COOKIE", value: "a=b" },
      { name: "set-cookie", value: "c=d" },
      { name: "X-Request-Id", value: "req-99" },
    ]);

    expect(redacted).toEqual([
      { name: "authorization", value: REDACTED_VALUE },
      { name: "COOKIE", value: REDACTED_VALUE },
      { name: "set-cookie", value: REDACTED_VALUE },
      { name: "X-Request-Id", value: "req-99" },
    ]);
  });
});
