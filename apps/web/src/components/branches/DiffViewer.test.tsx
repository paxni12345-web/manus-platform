/**
 * Unit tests for DiffViewer verifying oversized diffs render a summary instead of full patch.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { DiffViewer } from "./DiffViewer";

describe("DiffViewer", () => {
  afterEach(() => {
    cleanup();
  });

  it("renders small patches inline and summarizes oversized files", () => {
    const hugePatch = "+line\n".repeat(300);
    render(
      <DiffViewer
        maxPreviewBytes={1024}
        maxLines={50}
        files={[
          {
            path: "src/app.ts",
            additions: 2,
            deletions: 1,
            sizeBytes: 120,
            patch: "@@ -1 +1 @@\n-old\n+new",
          },
          {
            path: "dist/bundle.js",
            additions: 300,
            deletions: 0,
            sizeBytes: 250_000,
            patch: hugePatch,
          },
        ]}
      />,
    );

    expect(screen.getByText("src/app.ts")).toBeInTheDocument();
    expect(screen.getByText(/\+new/)).toBeInTheDocument();

    expect(screen.getByText("dist/bundle.js")).toBeInTheDocument();
    expect(screen.getByText(/Oversized diff summary/i)).toBeInTheDocument();
    expect(screen.queryByText(/\+line/)).not.toBeInTheDocument();
  });
});
