/**
 * Unit tests for ConsentToggle verifying disable confirmation explains what is deleted.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ConsentToggle } from "./ConsentToggle";

describe("ConsentToggle", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("confirms what will be stopped and deleted before disabling", () => {
    const onToggle = vi.fn();
    render(<ConsentToggle enabled={true} onToggle={onToggle} />);

    fireEvent.click(screen.getByRole("button", { name: /Disable Learning/i }));
    expect(onToggle).not.toHaveBeenCalled();

    const dialog = screen.getByRole("alertdialog", {
      name: /Confirm disabling self-learning/i,
    });
    expect(dialog).toHaveTextContent(/cancels pending proposals/i);
    expect(dialog).toHaveTextContent(/deletes unapproved draft artifacts/i);

    fireEvent.click(screen.getByRole("button", { name: /Confirm Disable/i }));
    expect(onToggle).toHaveBeenCalledWith(false);
  });
});
