/**
 * Unit tests for PolicyEditor verifying RBAC gating, save flow, and 409 conflict display.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { OrgPolicies } from "@/hooks/use-org";
import { ApiClientError } from "@/lib/api-client";

import { PolicyEditor } from "./PolicyEditor";

const SAMPLE_POLICIES: OrgPolicies = {
  allow_external_connectors: true,
  allow_public_share: false,
  require_sso: false,
  data_retention_days: 90,
};

describe("PolicyEditor", () => {
  afterEach(() => {
    cleanup();
  });

  it("disables editing when actor lacks policies:write permission", () => {
    render(<PolicyEditor policies={SAMPLE_POLICIES} actorRole="member" onSave={vi.fn()} />);
    expect(screen.getByRole("button", { name: "Save policies" })).toBeDisabled();
  });

  it("displays 409 conflict alert and invokes onReload", async () => {
    const onSave = vi.fn().mockRejectedValue(
      new ApiClientError({
        status: 409,
        code: "INVALID_TRANSITION",
        message: "Version conflict",
      }),
    );
    const onReload = vi.fn();

    render(
      <PolicyEditor
        policies={SAMPLE_POLICIES}
        actorRole="owner"
        onSave={onSave}
        onReload={onReload}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Save policies" }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(/409/);
    });

    fireEvent.click(screen.getByRole("button", { name: "Reload latest" }));
    expect(onReload).toHaveBeenCalledTimes(1);
  });
});
