/**
 * Unit tests for OAuthButtons verifying localized labels, PKCE redirect URLs, and disabled states.
 *
 * Purpose: Confirm Google/GitHub click actions build safe backend authorize URLs with S256 PKCE.
 * Constraints: Zero `any`, cleans DOM between tests via React Testing Library, < 100 LOC.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useUiStore } from "@/stores/ui-store";
import { OAuthButtons } from "./OAuthButtons";

describe("OAuthButtons", () => {
  beforeEach(() => {
    useUiStore.getState().resetUi();
  });

  afterEach(() => {
    cleanup();
  });

  it("renders Thai default labels and switches cleanly to English", () => {
    const { rerender } = render(<OAuthButtons />);
    expect(screen.getByRole("button", { name: "ดำเนินการต่อด้วย Google" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "ดำเนินการต่อด้วย GitHub" })).toBeInTheDocument();

    rerender(<OAuthButtons locale="en" />);
    expect(screen.getByRole("button", { name: "Continue with Google" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Continue with GitHub" })).toBeInTheDocument();
  });

  it("redirects to Google OAuth authorize endpoint with PKCE S256 parameters and safe next path", async () => {
    const onNavigate = vi.fn();
    render(
      <OAuthButtons
        apiBaseUrl="http://api.local"
        redirectTo="/tasks/123"
        locale="en"
        onNavigate={onNavigate}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Continue with Google" }));

    await waitFor(() => {
      expect(onNavigate).toHaveBeenCalledTimes(1);
    });
    const firstCall = onNavigate.mock.calls[0];
    expect(firstCall?.[1]).toBe("google");
    const parsed = new URL(String(firstCall?.[0]));
    expect(parsed.origin + parsed.pathname).toBe("http://api.local/v1/auth/oauth/google/authorize");
    expect(parsed.searchParams.get("next")).toBe("/tasks/123");
    expect(parsed.searchParams.get("code_challenge_method")).toBe("S256");
    expect(parsed.searchParams.get("code_challenge")).toBeTruthy();
    expect(parsed.searchParams.get("state")).toBeTruthy();
  });

  it("routes GitHub button to github provider and drops unsafe open-redirect paths", async () => {
    const onNavigate = vi.fn();
    render(
      <OAuthButtons
        apiBaseUrl="http://api.local"
        redirectTo="//evil.example.com"
        locale="en"
        onNavigate={onNavigate}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Continue with GitHub" }));

    await waitFor(() => {
      expect(onNavigate).toHaveBeenCalledTimes(1);
    });
    const firstCall = onNavigate.mock.calls[0];
    expect(firstCall?.[1]).toBe("github");
    const parsed = new URL(String(firstCall?.[0]));
    expect(parsed.pathname).toBe("/v1/auth/oauth/github/authorize");
    expect(parsed.searchParams.get("next")).toBeNull();
  });

  it("disables both buttons while disabled or loadingProvider is active", () => {
    const onNavigate = vi.fn();
    render(<OAuthButtons loadingProvider="google" locale="en" onNavigate={onNavigate} />);

    const googleBtn = screen.getByRole("button", { name: "Signing in..." });
    const githubBtn = screen.getByRole("button", { name: "Continue with GitHub" });
    expect(googleBtn).toBeDisabled();
    expect(githubBtn).toBeDisabled();

    fireEvent.click(githubBtn);
    expect(onNavigate).not.toHaveBeenCalled();
  });
});
