/**
 * Unit tests for LoginForm covering Thai/English rendering, error alerts, and OAuth integration.
 *
 * Purpose: Verify authentication error banners, dev-bypass notices, and login/signup switching.
 * Constraints: Zero `any`, tests error display for mapped and unknown error codes, < 100 LOC.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useUiStore } from "@/stores/ui-store";
import { LoginForm } from "./LoginForm";

describe("LoginForm", () => {
  beforeEach(() => {
    useUiStore.getState().resetUi();
  });

  afterEach(() => {
    cleanup();
  });

  it("renders Thai default heading, subtitle, and omits alert banner without error", () => {
    render(<LoginForm />);
    expect(screen.getByRole("heading", { name: "เข้าสู่ระบบ Manus Platform" })).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "ดำเนินการต่อด้วย Google" })).toBeInTheDocument();
  });

  it("displays localized OAuth and session error messages cleanly", () => {
    const { rerender } = render(<LoginForm error="state_mismatch" locale="th" />);
    expect(screen.getByRole("alert")).toHaveTextContent(
      "ตรวจสอบสถานะความปลอดภัยไม่ผ่าน กรุณาลองใหม่",
    );

    rerender(<LoginForm error="session_expired" locale="en" />);
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Your session expired. Please sign in again.",
    );

    rerender(<LoginForm error="Custom gateway timeout" locale="en" />);
    expect(screen.getByRole("alert")).toHaveTextContent("Custom gateway timeout");
  });

  it("shows dev bypass notice when enabled and switches cleanly to signup mode", () => {
    render(<LoginForm mode="signup" locale="en" showDevBypassNotice />);
    expect(
      screen.getByRole("heading", { name: "Create your Manus Platform account" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent(
      "Single-user local development bypass is active",
    );
    expect(screen.getByRole("link", { name: /Already have an account/i })).toHaveAttribute(
      "href",
      "/login",
    );
  });

  it("propagates OAuth redirect callback when provider button is clicked", async () => {
    const onNavigate = vi.fn();
    render(
      <LoginForm
        locale="en"
        apiBaseUrl="http://api.local"
        redirectTo="/tasks"
        onNavigate={onNavigate}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Continue with Google" }));
    await waitFor(() => {
      expect(onNavigate).toHaveBeenCalledTimes(1);
    });
    expect(onNavigate.mock.calls[0]?.[1]).toBe("google");
  });
});
