import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { PermissionDisclosure } from "./PermissionDisclosure";

afterEach(cleanup);

describe("PermissionDisclosure", () => {
  it("displays every requested permission completely", () => {
    const perms = ["files:read", "network:outbound", "db:read", "custom:export"];
    render(<PermissionDisclosure permissions={perms} />);

    for (const perm of perms) {
      expect(screen.getByText(perm)).toBeInTheDocument();
    }
    expect(screen.getByText("Read workspace files")).toBeInTheDocument();
    expect(screen.getByText("Make outbound HTTP requests")).toBeInTheDocument();
  });
});
