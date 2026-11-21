import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

afterEach(cleanup);

import type { SkillItem } from "@/hooks/use-skills";

import { SkillDetail } from "./SkillDetail";

const SKILL: SkillItem = {
  id: "sk-1",
  name: "web-researcher",
  description: "Deep web research skill.",
  scope: "builtin",
  version: "1.2.0",
  installed: false,
  enabled: false,
};

describe("SkillDetail", () => {
  it("renders sanitized markdown and strips unsafe script/event handlers", () => {
    const unsafeMd = [
      "# Usage",
      "",
      "Run this skill safely.",
      "",
      '<script>alert("xss")</script>',
      '<img src="x" onerror="alert(1)" />',
      '<a href="javascript:alert(1)">Click</a>',
    ].join("\n");

    render(<SkillDetail skill={SKILL} markdown={unsafeMd} permissions={["net:read"]} />);

    const container = screen.getByTestId("skill-markdown");
    expect(container).toHaveTextContent("Usage");
    expect(container).toHaveTextContent("Run this skill safely.");
    expect(container.querySelector("script")).toBeNull();
    expect(container.innerHTML).not.toContain("onerror");
    expect(container.innerHTML).not.toContain("javascript:");
    expect(screen.getByText("net:read")).toBeInTheDocument();
  });

  it("invokes onInstall when Install Skill is clicked", () => {
    const onInstall = vi.fn();
    render(<SkillDetail skill={SKILL} onInstall={onInstall} />);
    fireEvent.click(screen.getByRole("button", { name: "Install Skill" }));
    expect(onInstall).toHaveBeenCalledWith(SKILL);
  });
});
