/**
 * Unit tests for NotificationBell verifying unread badge display and decrement on read.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useNotificationStore, type NotificationItem } from "@/stores/notification-store";

import { NotificationBell } from "./NotificationBell";

vi.mock("next/link", () => ({
  default: ({ href, children, ...rest }: { href: string; children: ReactNode }) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
}));

const SAMPLE_ITEMS: readonly NotificationItem[] = [
  {
    id: "n-1",
    type: "task_completed",
    title: "Task finished",
    body: "Report generated",
    read: false,
    created_at: "2026-11-20T10:00:00Z",
  },
  {
    id: "n-2",
    type: "task_failed",
    title: "Connector error",
    body: "Token expired",
    read: false,
    created_at: "2026-11-20T10:05:00Z",
  },
];

describe("NotificationBell", () => {
  beforeEach(() => {
    useNotificationStore.getState().reset();
    useNotificationStore.getState().setItems(SAMPLE_ITEMS);
  });

  afterEach(() => {
    cleanup();
  });

  it("shows unread count and decrements on read", () => {
    render(<NotificationBell />);

    const badge = screen.getByTestId("notification-unread-badge");
    expect(badge).toHaveTextContent("2");

    fireEvent.click(screen.getByRole("button", { name: "Notifications (2 unread)" }));
    expect(screen.getByRole("region", { name: "Recent notifications" })).toBeInTheDocument();

    fireEvent.click(screen.getByText("Task finished"));
    expect(screen.getByTestId("notification-unread-badge")).toHaveTextContent("1");

    fireEvent.click(screen.getByRole("button", { name: "Mark all read" }));
    expect(screen.queryByTestId("notification-unread-badge")).not.toBeInTheDocument();
  });
});
