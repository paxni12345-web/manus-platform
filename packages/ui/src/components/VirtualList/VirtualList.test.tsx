import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { VirtualList } from "./VirtualList";

describe("VirtualList", () => {
  beforeEach(() => {
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({
      width: 400,
      height: 300,
      top: 0,
      left: 0,
      bottom: 300,
      right: 400,
      x: 0,
      y: 0,
      toJSON: () => ({}),
    });
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("virtualizes 5,000 variable-height items and updates window on scroll", () => {
    const items = Array.from({ length: 5000 }, (_, i) => `Item #${i}`);

    render(
      <VirtualList
        items={items}
        height={300}
        overscan={2}
        estimateSize={(index) => (index % 2 === 0 ? 40 : 60)}
        renderItem={(item) => <div>{item}</div>}
      />,
    );

    const list = screen.getByRole("list", { name: "Virtualized list" });
    const initialRendered = screen.getAllByRole("listitem");
    expect(initialRendered.length).toBeGreaterThan(0);
    expect(initialRendered.length).toBeLessThan(30);
    expect(screen.getByText("Item #0")).toBeInTheDocument();
    expect(screen.queryByText("Item #4999")).not.toBeInTheDocument();

    // Scroll down to near the middle/end (5000 items * avg 50px = 250,000px)
    Object.defineProperty(list, "clientHeight", { configurable: true, value: 300 });
    Object.defineProperty(list, "scrollTop", { configurable: true, writable: true, value: 100000 });
    fireEvent.scroll(list);

    expect(screen.queryByText("Item #0")).not.toBeInTheDocument();
    expect(screen.getAllByRole("listitem").length).toBeLessThan(30);
  });

  it("has no accessibility violations", async () => {
    const items = ["Alpha", "Beta", "Gamma"];
    const { container } = render(
      <VirtualList
        items={items}
        height={200}
        estimateSize={() => 40}
        renderItem={(item) => <div>{item}</div>}
      />,
    );
    await expectNoA11yViolations(container);
  });
});
