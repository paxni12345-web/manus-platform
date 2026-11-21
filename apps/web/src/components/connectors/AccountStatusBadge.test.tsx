import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { AccountStatusBadge } from "./AccountStatusBadge";

afterEach(cleanup);

describe("AccountStatusBadge", () => {
  it("renders connected status with accessible label", () => {
    render(<AccountStatusBadge status="connected" />);
    const badge = screen.getByRole("status", { name: "Account status: Connected" });
    expect(badge).toHaveTextContent("Connected");
  });

  it("renders expired status", () => {
    render(<AccountStatusBadge status="expired" />);
    const badge = screen.getByRole("status", { name: "Account status: Expired" });
    expect(badge).toHaveTextContent("Expired");
  });

  it("renders error status", () => {
    render(<AccountStatusBadge status="error" />);
    const badge = screen.getByRole("status", { name: "Account status: Error" });
    expect(badge).toHaveTextContent("Error");
  });
});
