import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

afterEach(cleanup);

import type { ConnectorCatalogItem } from "@/hooks/use-connectors";

import { OAuthConnectDialog } from "./OAuthConnectDialog";

const OAUTH_CONNECTOR: ConnectorCatalogItem = {
  id: "github",
  name: "GitHub",
  provider: "github.com",
  description: "Code hosting",
  auth_type: "oauth2",
  scopes: ["repo:read", "user:email"],
};

describe("OAuthConnectDialog", () => {
  it("explains least-privilege scopes and submits authorization", async () => {
    const onConfirm = vi.fn().mockResolvedValue(undefined);
    const onOpenChange = vi.fn();

    render(
      <OAuthConnectDialog
        open
        onOpenChange={onOpenChange}
        connector={OAUTH_CONNECTOR}
        onConfirm={onConfirm}
      />,
    );

    expect(screen.getByText(/Least-privilege access:/i)).toBeInTheDocument();
    expect(screen.getByText(/minimum scopes needed/i)).toBeInTheDocument();
    expect(screen.getByText("repo:read")).toBeInTheDocument();
    expect(screen.getByText("user:email")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Account label (optional)"), {
      target: { value: "Work GitHub" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Authorize & Connect" }));

    await waitFor(() => {
      expect(onConfirm).toHaveBeenCalledWith({
        connector_id: "github",
        label: "Work GitHub",
        credentials: undefined,
      });
    });
  });

  it("validates required API key for api_key connectors", async () => {
    const onConfirm = vi.fn();
    render(
      <OAuthConnectDialog
        open
        onOpenChange={vi.fn()}
        connector={{ ...OAUTH_CONNECTOR, id: "openai", name: "OpenAI", auth_type: "api_key" }}
        onConfirm={onConfirm}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Save & Connect" }));
    expect(screen.getByRole("alert")).toHaveTextContent("API key is required.");
    expect(onConfirm).not.toHaveBeenCalled();
  });
});
