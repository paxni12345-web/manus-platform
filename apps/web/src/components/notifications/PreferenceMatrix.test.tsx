/**
 * Unit tests for PreferenceMatrix verifying preference rendering and toggle updates.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { NotificationPreferences } from "@/hooks/use-notifications";

import { PreferenceMatrix } from "./PreferenceMatrix";

const SAMPLE_PREFS: NotificationPreferences = {
  in_app: true,
  email_digest: false,
  task_completed: true,
  task_failed: true,
};

describe("PreferenceMatrix", () => {
  afterEach(() => {
    cleanup();
  });

  it("renders preferences and calls onUpdate on toggle", async () => {
    const onUpdate = vi.fn().mockResolvedValue({ ...SAMPLE_PREFS, email_digest: true });
    render(<PreferenceMatrix preferences={SAMPLE_PREFS} onUpdate={onUpdate} />);

    const digestCheckbox = screen.getByLabelText(/Email digest/i) as HTMLInputElement;
    expect(digestCheckbox.checked).toBe(false);

    fireEvent.click(digestCheckbox);
    await waitFor(() => {
      expect(onUpdate).toHaveBeenCalledWith({ email_digest: true });
    });
  });
});
