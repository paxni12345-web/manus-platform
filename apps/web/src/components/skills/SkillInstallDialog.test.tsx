import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

afterEach(cleanup);

import type { SkillItem } from "@/hooks/use-skills";

import { SkillInstallDialog } from "./SkillInstallDialog";

const SKILL: SkillItem = {
  id: "sk-2",
  name: "code-reviewer",
  description: "Automated PR review assistant.",
  scope: "org",
  version: "2.0.0",
  installed: false,
  enabled: false,
};

describe("SkillInstallDialog", () => {
  it("requires confirmation checkbox before enabling Confirm Install", async () => {
    const onConfirm = vi.fn().mockResolvedValue(undefined);
    const onOpenChange = vi.fn();

    render(
      <SkillInstallDialog
        open
        onOpenChange={onOpenChange}
        skill={SKILL}
        permissions={["repo:read"]}
        onConfirm={onConfirm}
      />,
    );

    const confirmBtn = screen.getByRole("button", { name: "Confirm Install" });
    expect(confirmBtn).toBeDisabled();
    expect(screen.getByText("repo:read")).toBeInTheDocument();

    fireEvent.click(
      screen.getByRole("checkbox", {
        name: /I have reviewed these permissions and confirm installing this skill/i,
      }),
    );
    expect(confirmBtn).toBeEnabled();

    fireEvent.click(confirmBtn);
    await waitFor(() => {
      expect(onConfirm).toHaveBeenCalledWith(SKILL);
    });
  });
});
