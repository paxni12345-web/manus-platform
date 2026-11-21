import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { Alert } from "./Alert";

describe("Alert", () => {
  it("uses role='status' for non-urgent variants and role='alert' for danger/urgent", () => {
    render(
      <div>
        <Alert variant="info" title="Heads up">
          Non-urgent info
        </Alert>
        <Alert variant="danger" title="Critical">
          Urgent error
        </Alert>
        <Alert variant="warning" urgent title="Urgent warning">
          Act now
        </Alert>
      </div>,
    );

    expect(screen.getByRole("status")).toHaveTextContent("Non-urgent info");
    const alerts = screen.getAllByRole("alert");
    expect(alerts).toHaveLength(2);
  });

  it("calls onDismiss when dismiss button is clicked", () => {
    const onDismiss = vi.fn();
    render(
      <Alert variant="warning" dismissible onDismiss={onDismiss}>
        Dismiss me
      </Alert>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Dismiss alert" }));
    expect(onDismiss).toHaveBeenCalledTimes(1);
  });

  it("has no accessibility violations", async () => {
    const { container } = render(
      <Alert variant="success" title="Saved" dismissible>
        Changes have been persisted.
      </Alert>,
    );
    await expectNoA11yViolations(container);
  });
});
