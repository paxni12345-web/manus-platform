import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

afterEach(cleanup);

import type { ConnectedAccount, ConnectorCatalogItem } from "@/hooks/use-connectors";

import { ConnectorCard } from "./ConnectorCard";

vi.mock("next/link", () => ({
  default: ({ href, children, ...rest }: { href: string; children: ReactNode }) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
}));

const GITHUB_CONNECTOR: ConnectorCatalogItem = {
  id: "github",
  name: "GitHub",
  provider: "github.com",
  description: "Access repositories and pull requests.",
  auth_type: "oauth2",
  scopes: ["repo:read"],
};

const EXPIRED_ACCOUNT: ConnectedAccount = {
  id: "acc-1",
  connector_id: "github",
  provider: "github.com",
  label: "octocat",
  status: "expired",
  connected_at: "2026-01-01T00:00:00Z",
};

describe("ConnectorCard", () => {
  it("renders Connect button when no account is linked", () => {
    const onConnect = vi.fn();
    render(<ConnectorCard connector={GITHUB_CONNECTOR} onConnect={onConnect} />);

    expect(screen.getByRole("link", { name: "GitHub" })).toHaveAttribute(
      "href",
      "/connectors/github",
    );
    fireEvent.click(screen.getByRole("button", { name: "Connect" }));
    expect(onConnect).toHaveBeenCalledWith(GITHUB_CONNECTOR);
  });

  it("renders Re-authenticate and Disconnect when account is expired", () => {
    const onDisconnect = vi.fn();
    const onReauth = vi.fn();
    render(
      <ConnectorCard
        connector={GITHUB_CONNECTOR}
        account={EXPIRED_ACCOUNT}
        onDisconnect={onDisconnect}
        onReauth={onReauth}
      />,
    );

    expect(screen.getByRole("status", { name: "Account status: Expired" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Re-authenticate" }));
    expect(onReauth).toHaveBeenCalledWith(EXPIRED_ACCOUNT);

    fireEvent.click(screen.getByRole("button", { name: "Disconnect" }));
    expect(onDisconnect).toHaveBeenCalledWith(EXPIRED_ACCOUNT);
  });
});
