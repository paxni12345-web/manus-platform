/**
 * Unit tests for ConsentDialog verifying non-recorded usage when declined.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ConsentDialog } from "./ConsentDialog";

describe("ConsentDialog", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("allows continuing without recording when consent is declined", () => {
    const onGrant = vi.fn();
    const onDecline = vi.fn();
    const onClose = vi.fn();

    render(
      <ConsentDialog
        open={true}
        onGrantRecording={onGrant}
        onUseWithoutRecording={onDecline}
        onClose={onClose}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: /Use without recording/i }));
    expect(onDecline).toHaveBeenCalledTimes(1);
    expect(onGrant).not.toHaveBeenCalled();
  });
});
