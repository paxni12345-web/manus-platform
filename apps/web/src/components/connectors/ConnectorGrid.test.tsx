import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

afterEach(cleanup);

import type { ConnectedAccount, ConnectorCatalogItem } from "@/hooks/use-connectors";

import { ConnectorGrid } from "./ConnectorGrid";

vi.mock("next/link", () => ({
  default: ({ href, children, ...rest }: { href: string; children: ReactNode }) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
}));

const CATALOG: ConnectorCatalogItem[] = [
  {
    id: "github",
    name: "GitHub",
    provider: "github.com",
    description: "Source code hosting",
    auth_type: "oauth2",
  },
  {
    id: "slack",
    name: "Slack",
    provider: "slack.com",
    description: "Team messaging",
    auth_type: "oauth2",
  },
];

const ACCOUNTS: ConnectedAccount[] = [
  {
    id: "acc-1",
    connector_id: "github",
    provider: "github.com",
    label: "octocat",
    status: "connected",
    connected_at: "2026-01-01T00:00:00Z",
  },
];

describe("ConnectorGrid", () => {
  it("renders all connectors and matches connected account", () => {
    render(<ConnectorGrid catalog={CATALOG} accounts={ACCOUNTS} />);
    expect(screen.getByText("GitHub")).toBeInTheDocument();
    expect(screen.getByText("Slack")).toBeInTheDocument();
    expect(screen.getByRole("status", { name: "Account status: Connected" })).toBeInTheDocument();
  });

  it("filters connectors by search query and shows empty state", () => {
    render(<ConnectorGrid catalog={CATALOG} accounts={ACCOUNTS} />);
    const input = screen.getByRole("searchbox", { name: "Filter connectors" });

    fireEvent.change(input, { target: { value: "slack" } });
    expect(screen.queryByText("GitHub")).not.toBeInTheDocument();
    expect(screen.getByText("Slack")).toBeInTheDocument();

    fireEvent.change(input, { target: { value: "nonexistent" } });
    expect(screen.getByText("No connectors match your filter.")).toBeInTheDocument();
  });
});
