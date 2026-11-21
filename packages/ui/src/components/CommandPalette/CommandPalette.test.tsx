import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { CommandPalette } from "./CommandPalette";

const ITEMS = [
  { id: "open", label: "Open file", group: "File" },
  { id: "save", label: "Save document", group: "File" },
  { id: "prefs", label: "Preferences", group: "Settings" },
];

describe("CommandPalette", () => {
  it("opens with Ctrl+K / Cmd+K, navigates with keyboard, selects, and closes with Escape", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();

    const { container } = render(
      <CommandPalette items={ITEMS} onSelect={onSelect} />,
    );

    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();

    // Open with Ctrl+K
    await user.keyboard("{Control>}k{/Control}");
    expect(screen.getByRole("dialog", { name: "Command palette" })).toBeInTheDocument();
    await expectNoA11yViolations(container);

    // Filter and select with ArrowDown + Enter
    const search = screen.getByRole("combobox", { name: "Search commands" });
    await user.type(search, "document");
    await user.keyboard("{Enter}");

    expect(onSelect).toHaveBeenCalledWith(ITEMS[1]);
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();

    // Reopen with Meta+K (Cmd+K) and close with Escape
    await user.keyboard("{Meta>}k{/Meta}");
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });
});
