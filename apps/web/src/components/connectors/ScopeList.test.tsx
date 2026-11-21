import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { ScopeList } from "./ScopeList";

afterEach(cleanup);

describe("ScopeList", () => {
  it("renders empty state when scopes list is empty", () => {
    render(<ScopeList scopes={[]} emptyText="No scopes needed." />);
    expect(screen.getByText("No scopes needed.")).toBeInTheDocument();
  });

  it("renders each scope with description", () => {
    render(<ScopeList scopes={["repo:read", "custom:write"]} />);
    const list = screen.getByRole("list", { name: "Requested scopes" });
    expect(list).toBeInTheDocument();
    expect(screen.getByText("repo:read")).toBeInTheDocument();
    expect(screen.getByText("Read repository metadata and source files")).toBeInTheDocument();
    expect(screen.getByText("custom:write")).toBeInTheDocument();
    expect(screen.getByText("Modify or manage this resource")).toBeInTheDocument();
  });
});
