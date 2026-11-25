/**
 * Unit tests for TimelineEditor verifying edited clips produce accurate spec.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { TimelineEditor, type TimelineSpec } from "./TimelineEditor";

describe("TimelineEditor", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("emits updated timeline spec when clip duration or order changes", () => {
    const initial: TimelineSpec = {
      clips: [
        { id: "c1", label: "Intro", startSec: 0, durationSec: 5 },
        { id: "c2", label: "Demo", startSec: 5, durationSec: 10 },
      ],
    };
    const onChange = vi.fn();

    render(<TimelineEditor spec={initial} onChange={onChange} />);

    fireEvent.change(screen.getByLabelText("Intro duration seconds"), {
      target: { value: "8" },
    });
    expect(onChange).toHaveBeenLastCalledWith({
      clips: [
        { id: "c1", label: "Intro", startSec: 0, durationSec: 8 },
        { id: "c2", label: "Demo", startSec: 5, durationSec: 10 },
      ],
    });

    fireEvent.click(screen.getByRole("button", { name: /Move Intro down/i }));
    expect(onChange).toHaveBeenLastCalledWith({
      clips: [
        { id: "c2", label: "Demo", startSec: 5, durationSec: 10 },
        { id: "c1", label: "Intro", startSec: 0, durationSec: 5 },
      ],
    });
  });
});
