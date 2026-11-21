import "@testing-library/jest-dom/vitest";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { ToastProvider, useToast } from "./Toast";

function Harness() {
  const { toast, clear } = useToast();
  return (
    <div>
      <button
        type="button"
        onClick={() => toast({ title: "Saved", description: "All good", variant: "success" })}
      >
        Add Success
      </button>
      <button
        type="button"
        onClick={() => toast({ title: "Failed", variant: "danger", duration: 1000 })}
      >
        Add Error
      </button>
      <button type="button" onClick={clear}>
        Clear
      </button>
    </div>
  );
}

describe("Toast", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("queues toasts, respects maxVisible, and auto-dismisses", () => {
    vi.useFakeTimers();
    render(
      <ToastProvider maxVisible={1} defaultDuration={2000}>
        <Harness />
      </ToastProvider>,
    );

    fireEvent.click(screen.getByRole("button", { name: "Add Success" }));
    fireEvent.click(screen.getByRole("button", { name: "Add Error" }));

    expect(screen.getByRole("status")).toHaveTextContent("Saved");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(2000);
    });
    expect(screen.queryByText("Saved")).not.toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("Failed");

    act(() => {
      vi.advanceTimersByTime(1000);
    });
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("has no accessibility violations", async () => {
    const { container } = render(
      <ToastProvider>
        <Harness />
      </ToastProvider>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Add Success" }));
    await expectNoA11yViolations(container);
  });
});
