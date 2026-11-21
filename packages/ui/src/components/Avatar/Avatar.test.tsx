import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { Avatar, getInitials } from "./Avatar";

describe("Avatar", () => {
  it("computes initials for Latin and Thai names", () => {
    expect(getInitials("Jane Doe")).toBe("JD");
    expect(getInitials("Alice")).toBe("A");
    expect(getInitials("สมชาย ใจดี")).toBe("สใ");
    expect(getInitials("กนกพร")).toBe("ก");
  });

  it("falls back to initials when image fails to load", () => {
    render(<Avatar src="/invalid.png" name="Jane Doe" />);
    const img = screen.getByRole("img", { name: "Jane Doe" });
    fireEvent.error(img);
    expect(screen.queryByRole("img", { name: "Jane Doe" })).toHaveTextContent("JD");
  });

  it("has no accessibility violations", async () => {
    const { container } = render(
      <div className="flex gap-2">
        <Avatar name="สมชาย ใจดี" status="online" />
        <Avatar name="Jane Doe" />
      </div>,
    );
    await expectNoA11yViolations(container);
  });
});
