/**
 * Tests for ConnectorAuthPrompt verifying scopes, authorize, and dismiss actions.
 */

import "@testing-library/jest-dom/vitest";

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ConnectorAuthPrompt } from "@/components/chat/ConnectorAuthPrompt";

describe("ConnectorAuthPrompt", () => {
  afterEach(() => {
    cleanup();
  });

  it("renders connector details and triggers authorize and dismiss callbacks", () => {
    const onAuthorize = vi.fn();
    const onDismiss = vi.fn();

    render(
      <ConnectorAuthPrompt
        connectorName="GitHub"
        provider="OAuth 2.0"
        reason="Needed to read repository issues."
        scopes={["repo:read", "issues:write"]}
        onAuthorize={onAuthorize}
        onDismiss={onDismiss}
      />,
    );

    expect(screen.getByText("Connect GitHub")).toBeInTheDocument();
    expect(screen.getByText("repo:read")).toBeInTheDocument();
    expect(screen.getByText("issues:write")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Authorize GitHub" }));
    expect(onAuthorize).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "Dismiss" }));
    expect(onDismiss).toHaveBeenCalledTimes(1);
  });
});
