import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { Banner } from "./Banner";

describe("Banner", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  it("renders announcement and passes accessibility checks", async () => {
    const { container } = render(
      <Banner variant="info" title="Notice">
        Maintenance tonight.
      </Banner>,
    );
    expect(screen.getByRole("status")).toHaveTextContent("Maintenance tonight.");
    await expectNoA11yViolations(container);
  });

  it("dismisses and remembers dismissed state in localStorage", async () => {
    const user = userEvent.setup();
    const onDismiss = vi.fn();
    const key = "banner-test-key";

    const { unmount } = render(
      <Banner variant="warning" storageKey={key} onDismiss={onDismiss}>
        Quota warning
      </Banner>,
    );

    expect(screen.getByRole("alert")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Dismiss banner" }));

    expect(onDismiss).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(window.localStorage.getItem(key)).toBe("dismissed");

    unmount();

    render(
      <Banner variant="warning" storageKey={key}>
        Quota warning
      </Banner>,
    );
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });
});
