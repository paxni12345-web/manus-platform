import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { Textarea } from "./Textarea";

describe("Textarea", () => {
  it("counts Thai graphemes accurately without overcounting combining vowels and tone marks", () => {
    // "น้ำ" has 3 UTF-16 code units (น + ้ + ำ) but 1 grapheme cluster in Intl.Segmenter("th")
    render(<Textarea label="ข้อความ" defaultValue="น้ำ" maxGraphemes={10} />);
    expect("น้ำ".length).toBe(3);
    expect(screen.getByTestId("textarea-counter")).toHaveTextContent("1 / 10");

    // "ก้ำกึ่ง" has 7 UTF-16 code units but 3 grapheme clusters (ก้ำ, กึ่, ง)
    const input = screen.getByRole("textbox", { name: "ข้อความ" });
    fireEvent.change(input, { target: { value: "ก้ำกึ่ง" } });
    expect("ก้ำกึ่ง".length).toBe(7);
    expect(screen.getByTestId("textarea-counter")).toHaveTextContent("3 / 10");
  });

  it("marks aria-invalid when exceeding maxGraphemes", () => {
    const onChange = vi.fn();
    render(<Textarea label="Bio" maxGraphemes={3} onChange={onChange} />);

    const input = screen.getByRole("textbox", { name: "Bio" });
    fireEvent.change(input, { target: { value: "abcd" } });

    expect(onChange).toHaveBeenCalledWith("abcd");
    expect(input).toHaveAttribute("aria-invalid", "true");
  });

  it("has no accessibility violations", async () => {
    const { container } = render(
      <Textarea label="คำอธิบาย" description="กรอกรายละเอียด" defaultValue="สวัสดี" />,
    );
    await expectNoA11yViolations(container);
  });
});
