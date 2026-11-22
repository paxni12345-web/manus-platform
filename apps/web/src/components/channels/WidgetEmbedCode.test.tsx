/**
 * Unit tests for WidgetEmbedCode verifying non-allowlisted domains are blocked.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { WidgetEmbedCode, isDomainAllowed } from "./WidgetEmbedCode";

describe("WidgetEmbedCode", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("blocks domains not in the allowlist and permits listed ones", () => {
    expect(isDomainAllowed("app.example.com", ["app.example.com"])).toBe(true);
    expect(isDomainAllowed("evil.example.net", ["app.example.com"])).toBe(false);

    render(
      <WidgetEmbedCode
        widgetId="wgt_123"
        allowedDomains={["app.example.com"]}
        activeDomain="evil.example.net"
        onAddDomain={vi.fn()}
      />,
    );

    expect(screen.getByRole("alert")).toHaveTextContent(
      /evil\.example\.net is not in the allowlist/i,
    );
  });
});
