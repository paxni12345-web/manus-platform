import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { Timeline } from "./Timeline";

const unsortedItems = [
  { id: "b", title: "Second", timestamp: "2026-11-21T10:00:00Z" },
  { id: "a", title: "First", timestamp: "2026-11-21T08:00:00Z" },
  { id: "c", title: "Third", timestamp: "2026-11-21T12:00:00Z" },
];

describe("Timeline", () => {
  it("orders events chronologically in ascending and descending order", () => {
    const { rerender } = render(<Timeline items={unsortedItems} order="asc" />);
    const ascHeadings = screen.getAllByRole("heading", { level: 3 }).map((h) => h.textContent);
    expect(ascHeadings).toEqual(["First", "Second", "Third"]);

    rerender(<Timeline items={unsortedItems} order="desc" />);
    const descHeadings = screen.getAllByRole("heading", { level: 3 }).map((h) => h.textContent);
    expect(descHeadings).toEqual(["Third", "Second", "First"]);
  });

  it("has no accessibility violations", async () => {
    const { container } = render(<Timeline items={unsortedItems} />);
    await expectNoA11yViolations(container);
  });
});
