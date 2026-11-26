/**
 * Component tests for AppPicker verifying narrow least-privilege defaults.
 */

import "@testing-library/jest-dom/vitest";

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AppPicker } from "@/components/gui/AppPicker";

describe("AppPicker", () => {
  afterEach(() => {
    cleanup();
  });

  it("starts with a narrow default allowlist and toggles apps cleanly", () => {
    const onChange = vi.fn();
    render(<AppPicker onChange={onChange} />);

    const browser = screen.getByLabelText("Chromium Browser") as HTMLInputElement;
    const terminal = screen.getByLabelText("Terminal") as HTMLInputElement;
    const files = screen.getByLabelText("File Manager") as HTMLInputElement;

    expect(browser.checked).toBe(true);
    expect(terminal.checked).toBe(false);
    expect(files.checked).toBe(false);

    fireEvent.click(terminal);
    expect(terminal.checked).toBe(true);
    expect(onChange).toHaveBeenCalledWith(["chromium", "terminal"]);
  });
});
