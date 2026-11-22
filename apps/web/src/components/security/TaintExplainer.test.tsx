/**
 * Unit tests for TaintExplainer verifying plain-language copy without technical jargon.
 *
 * Purpose: Ensure approval explanations are clear to non-technical users and actions fire cleanly.
 * Constraints: Zero `any`, isolated jsdom cleanup, < 150 LOC.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { TaintExplainer } from "./TaintExplainer";

const JARGON_TERMS = ["taint", "provenance", "exfiltration", "sink", "payload"];

describe("TaintExplainer", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders plain-language source explanations without technical jargon", () => {
    const { container } = render(
      <TaintExplainer
        sources={["untrusted_web", "untrusted_file", "secret"]}
        actionLabel="Send an email"
      />
    );

    expect(screen.getByText(/Please check before continuing: Send an email/)).toBeInTheDocument();
    expect(screen.getByText("From a website you visited")).toBeInTheDocument();
    expect(screen.getByText("From a file you opened or uploaded")).toBeInTheDocument();
    expect(screen.getByText("Includes private account details")).toBeInTheDocument();

    const fullText = (container.textContent ?? "").toLowerCase();
    for (const term of JARGON_TERMS) {
      expect(fullText).not.toContain(term);
    }
  });

  it("invokes onApprove and onDeny callbacks when buttons are clicked", () => {
    const onApprove = vi.fn();
    const onDeny = vi.fn();

    render(
      <TaintExplainer
        sources={["untrusted_tool"]}
        actionLabel="Share report"
        onApprove={onApprove}
        onDeny={onDeny}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: "Allow once" }));
    expect(onApprove).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "Cancel action" }));
    expect(onDeny).toHaveBeenCalledTimes(1);
  });
});
