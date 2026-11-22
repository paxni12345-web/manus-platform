/**
 * Unit tests for VerdictPanel verifying screen-reader accessibility for pass/fail/uncertain.
 *
 * Purpose: Ensure statuses (`pass ✓`, `fail ✗`, `uncertain ?`), evidence, and rounds are accessible.
 * Constraints: Zero `any`, isolated cleanup, <= 120 LOC.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { VerdictPanel, type Verdict } from "./VerdictPanel";

describe("VerdictPanel", () => {
  afterEach(() => {
    cleanup();
  });

  it("exposes screen-reader accessible labels and roles for pass, fail, and uncertain", () => {
    const verdict: Verdict = {
      overall: "uncertain",
      summary: "One item failed and one item is uncertain.",
      per_item: [
        {
          criterion_id: "c1",
          checker: "file_exists",
          outcome: "pass",
          reason: "Found output.pdf",
          evidence_refs: [
            {
              id: "ev1",
              kind: "file",
              path: "output.pdf",
              snippet: "PDF header valid",
            },
          ],
        },
        {
          criterion_id: "c2",
          checker: "test_pass",
          outcome: "fail",
          reason: "2 unit tests failed",
        },
        {
          criterion_id: "c3",
          checker: "llm_judge",
          outcome: "uncertain",
          reason: "Insufficient evidence in log",
        },
      ],
    };

    render(
      <VerdictPanel
        verdict={verdict}
        criteria={[
          {
            id: "c1",
            text: "PDF generated",
            checker: "file_exists",
            required: true,
            edited_by: "agent",
            locked: false,
          },
          {
            id: "c2",
            text: "Tests pass",
            checker: "test_pass",
            required: true,
            edited_by: "agent",
            locked: false,
          },
          {
            id: "c3",
            text: "Tone matches brief",
            checker: "llm_judge",
            required: false,
            edited_by: "user",
            locked: true,
          },
        ]}
        rounds={[
          {
            round_number: 1,
            failed_criteria_ids: ["c2"],
            fixes_applied: ["Fixed assertion in test_summary.py"],
            rechecked_ids: ["c2"],
            verdict: { overall: "uncertain" },
          },
        ]}
      />
    );

    expect(screen.getByRole("region", { name: "Verification verdict" })).toBeInTheDocument();
    expect(screen.getByLabelText("Overall Status: uncertain")).toHaveTextContent("uncertain ?");
    expect(screen.getByLabelText("PDF generated: Status: pass")).toHaveTextContent("pass ✓");
    expect(screen.getByLabelText("Tests pass: Status: fail")).toHaveTextContent("fail ✗");
    expect(screen.getByLabelText("Tone matches brief: Status: uncertain")).toHaveTextContent("uncertain ?");
    expect(screen.getByRole("list", { name: "Item evidence" })).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Repair rounds" })).toBeInTheDocument();
  });
});
