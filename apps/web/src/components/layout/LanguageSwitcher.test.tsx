/**
 * Unit tests for LanguageSwitcher verifying Thai (`th`) default and `th`/`en` locale switching.
 *
 * Purpose: Verify ui-store updates, cookie & `<html lang>` synchronization, and authenticated profile persistence.
 * Constraints: Zero `any`, isolated store/cookie cleanup, < 120 LOC.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { LOCALE_COOKIE_NAME } from "@/i18n/config";
import { apiClient } from "@/lib/api-client";
import { useAuthStore } from "@/stores/auth-store";
import { useUiStore } from "@/stores/ui-store";

import { LanguageSwitcher } from "./LanguageSwitcher";

describe("LanguageSwitcher", () => {
  beforeEach(() => {
    useUiStore.getState().resetUi();
    useAuthStore.getState().reset();
    document.documentElement.lang = "th";
    document.cookie = `${LOCALE_COOKIE_NAME}=; Path=/; Max-Age=0`;
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("defaults to Thai (th) and switches between Thai and English", () => {
    const onLocaleChange = vi.fn();
    render(<LanguageSwitcher onLocaleChange={onLocaleChange} />);

    const thBtn = screen.getByRole("button", { name: "ไทย" });
    const enBtn = screen.getByRole("button", { name: "English" });

    expect(thBtn).toHaveAttribute("aria-pressed", "true");
    expect(enBtn).toHaveAttribute("aria-pressed", "false");

    fireEvent.click(enBtn);
    expect(useUiStore.getState().locale).toBe("en");
    expect(document.documentElement.lang).toBe("en");
    expect(document.cookie).toContain(`${LOCALE_COOKIE_NAME}=en`);
    expect(onLocaleChange).toHaveBeenCalledWith("en");
    expect(enBtn).toHaveAttribute("aria-pressed", "true");

    fireEvent.click(thBtn);
    expect(useUiStore.getState().locale).toBe("th");
    expect(document.documentElement.lang).toBe("th");
    expect(document.cookie).toContain(`${LOCALE_COOKIE_NAME}=th`);
    expect(onLocaleChange).toHaveBeenCalledWith("th");
  });

  it("syncs selected locale via apiClient.updateMe only when authenticated", async () => {
    const mockUser = {
      id: "u1",
      email: "a@example.com",
      name: "Alice",
      locale: "en" as const,
      plan: "free",
      created_at: "2026-11-14T00:00:00Z",
    };
    const updateSpy = vi.spyOn(apiClient, "updateMe").mockResolvedValue(mockUser);

    const { rerender } = render(<LanguageSwitcher />);
    fireEvent.click(screen.getByRole("button", { name: "English" }));
    expect(updateSpy).not.toHaveBeenCalled();

    useUiStore.getState().setLocale("th");
    useAuthStore.getState().setAuthenticated(mockUser);
    rerender(<LanguageSwitcher />);

    fireEvent.click(screen.getByRole("button", { name: "English" }));
    await waitFor(() => {
      expect(updateSpy).toHaveBeenCalledWith({ locale: "en" });
    });
  });
});
