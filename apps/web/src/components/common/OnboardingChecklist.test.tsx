/**
 * Unit tests for OnboardingChecklist verifying progress calculation and step toggling.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { OnboardingChecklist, type OnboardingStep } from "./OnboardingChecklist";

vi.mock("next/link", () => ({
  default: ({ href, children, ...rest }: { href: string; children: ReactNode }) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
}));

const STEPS: readonly OnboardingStep[] = [
  { id: "s1", title: "Create workspace", completed: true, href: "/org" },
  { id: "s2", title: "Connect a tool", completed: false, href: "/settings" },
];

describe("OnboardingChecklist", () => {
  afterEach(() => {
    cleanup();
  });

  it("displays completion count and toggles step on click", () => {
    const onToggleStep = vi.fn();
    const onDismiss = vi.fn();

    render(
      <OnboardingChecklist
        steps={STEPS}
        onToggleStep={onToggleStep}
        onDismiss={onDismiss}
      />,
    );

    expect(screen.getByText("1 of 2 completed")).toBeInTheDocument();

    fireEvent.click(screen.getByText("Connect a tool"));
    expect(onToggleStep).toHaveBeenCalledWith("s2");

    fireEvent.click(screen.getByRole("button", { name: "Dismiss checklist" }));
    expect(onDismiss).toHaveBeenCalledTimes(1);
  });
});
