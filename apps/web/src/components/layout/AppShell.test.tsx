/**
 * Unit tests for AppShell verifying desktop/mobile layout chrome, focus order, providers, and chromeless routes.
 *
 * Purpose: Validate B29 exit criteria (desktop/mobile switching, skip link focus-order, i18n/Query/Toast providers).
 * Constraints: Zero `any`, explicit cleanup, < 180 LOC.
 */

import "@testing-library/jest-dom/vitest";
import { useQueryClient } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { useTranslations } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useToast } from "@/components/ui/Toast";
import { useAuthStore } from "@/stores/auth-store";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

import { AppShell, useMobilePane } from "./AppShell";

let mockPathname = "/tasks/t_1";

vi.mock("next/navigation", () => ({
  usePathname: () => mockPathname,
}));

function stubMatchMedia(): void {
  Object.defineProperty(window, "matchMedia", {
    writable: true,
    configurable: true,
    value: vi.fn().mockReturnValue({
      matches: true,
      media: "(prefers-color-scheme: dark)",
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    }),
  });
}

function ProbeChild() {
  const client = useQueryClient();
  const tCommon = useTranslations("common");
  const { toast } = useToast();
  const { mobilePane } = useMobilePane();
  return (
    <div>
      <span data-testid="probe-app">{tCommon("appName")}</span>
      <span data-testid="probe-pane">{mobilePane}</span>
      <span data-testid="probe-query">{client ? "ready" : "missing"}</span>
      <button type="button" onClick={() => toast({ title: "Saved ok", variant: "success" })}>
        Trigger Toast
      </button>
    </div>
  );
}

describe("AppShell", () => {
  beforeEach(() => {
    stubMatchMedia();
    mockPathname = "/tasks/t_1";
    useUiStore.getState().resetUi();
    useTaskStore.getState().reset();
    useAuthStore.getState().reset();
    document.documentElement.lang = "th";
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("places skip-to-content first in DOM/focus order and wires Query, Intl, Toast, and MobilePane", () => {
    const { container } = render(
      <AppShell initialLocale="en">
        <ProbeChild />
      </AppShell>,
    );

    const firstLink = container.querySelector("a");
    expect(firstLink).toHaveAttribute("href", "#main-content");
    expect(firstLink).toHaveTextContent("Skip to main content");
    expect(document.documentElement.lang).toBe("en");

    expect(screen.getByTestId("probe-app")).toHaveTextContent("Manus Platform");
    expect(screen.getByTestId("probe-query")).toHaveTextContent("ready");
    expect(screen.getByTestId("probe-pane")).toHaveTextContent("chat");

    const main = screen.getByRole("main");
    expect(main).toHaveAttribute("id", "main-content");
    expect(main).toHaveAttribute("data-mobile-pane", "chat");

    fireEvent.click(screen.getByRole("tab", { name: "Computer" }));
    expect(main).toHaveAttribute("data-mobile-pane", "computer");
    expect(screen.getByTestId("probe-pane")).toHaveTextContent("computer");

    fireEvent.click(screen.getByRole("button", { name: "Trigger Toast" }));
    expect(screen.getByText("Saved ok")).toBeInTheDocument();
  });

  it("opens mobile sidebar drawer from TopBar menu button and defaults to Thai locale", () => {
    render(
      <AppShell>
        <div>Workspace body</div>
      </AppShell>,
    );

    expect(document.documentElement.lang).toBe("th");
    expect(screen.getByRole("main")).toContainElement(screen.getByText("Workspace body"));

    const banner = screen.getByRole("banner");
    fireEvent.click(within(banner).getByRole("button", { name: "สลับแถบด้านข้าง" }));
    expect(screen.getByRole("dialog")).toBeInTheDocument();

    fireEvent.click(screen.getAllByRole("button", { name: "ปิด" })[0]!);
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("hides shell chrome automatically on auth and public share routes", () => {
    mockPathname = "/login";
    const { rerender } = render(
      <AppShell initialLocale="en">
        <div>Login screen</div>
      </AppShell>,
    );

    expect(screen.getByRole("main")).toContainElement(screen.getByText("Login screen"));
    expect(screen.queryByRole("complementary")).not.toBeInTheDocument();
    expect(screen.queryByRole("tablist")).not.toBeInTheDocument();

    mockPathname = "/share/public-token";
    rerender(
      <AppShell initialLocale="en">
        <div>Shared replay</div>
      </AppShell>,
    );

    expect(screen.getByText("Shared replay")).toBeInTheDocument();
    expect(screen.queryByRole("banner")).not.toBeInTheDocument();
  });
});
