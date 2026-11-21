/**
 * Unit tests for TemplateVariableForm verifying required-field blocking and submission.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { TemplateVariable } from "@/hooks/use-templates";

import { TemplateVariableForm } from "./TemplateVariableForm";

const VARIABLES: TemplateVariable[] = [
  { name: "topic", label: "Research Topic", required: true },
  { name: "depth", label: "Depth", required: false, default_value: "standard" },
];

describe("TemplateVariableForm", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("blocks submit when required fields are empty and submits when filled", async () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(
      <TemplateVariableForm variables={VARIABLES} onSubmit={onSubmit} locale="en" />,
    );

    expect(screen.getByLabelText("Depth")).toHaveValue("standard");

    fireEvent.click(screen.getByRole("button", { name: "Start task from template" }));
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Required fields cannot be empty: Research Topic",
    );
    expect(onSubmit).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText(/Research Topic/), {
      target: { value: "AI Agents 2026" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Start task from template" }));

    await waitFor(() => {
      expect(onSubmit).toHaveBeenCalledWith({
        variables: { topic: "AI Agents 2026", depth: "standard" },
      });
    });
  });
});
