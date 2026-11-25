/**
 * Unit tests for SsoSetupWizard verifying all 3 setup steps and callbacks.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { SsoSetupWizard } from "./SsoSetupWizard";

describe("SsoSetupWizard", () => {
  afterEach(() => {
    cleanup();
  });

  it("walks through protocol selection, credentials, domain verification, and save", async () => {
    const onSaveConfig = vi.fn().mockResolvedValue(undefined);
    const onVerifyDomain = vi.fn().mockResolvedValue(undefined);

    render(
      <SsoSetupWizard
        onSaveConfig={onSaveConfig}
        onVerifyDomain={onVerifyDomain}
      />,
    );

    // Step 1: choose SAML and proceed
    fireEvent.click(screen.getByRole("button", { name: /saml/i }));
    fireEvent.click(screen.getByRole("button", { name: /Next: Credentials/i }));

    // Step 2: fill credentials
    fireEvent.change(screen.getByLabelText(/Corporate domain/i), {
      target: { value: "acme.com" },
    });
    fireEvent.change(screen.getByLabelText(/IdP Entity ID/i), {
      target: { value: "https://idp.acme.com/metadata" },
    });
    fireEvent.change(screen.getByLabelText(/IdP SSO URL/i), {
      target: { value: "https://idp.acme.com/sso" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Next: Verify Domain/i }));

    // Step 3: verify DNS TXT and save config with SSO enforcement
    fireEvent.click(screen.getByLabelText(/Enforce SSO/i));
    fireEvent.click(screen.getByRole("button", { name: /Verify DNS TXT/i }));
    await waitFor(() => {
      expect(onVerifyDomain).toHaveBeenCalledWith("acme.com");
    });

    fireEvent.click(screen.getByRole("button", { name: /Save SSO Configuration/i }));
    await waitFor(() => {
      expect(onSaveConfig).toHaveBeenCalledWith({
        type: "saml",
        domain: "acme.com",
        issuerOrEntityId: "https://idp.acme.com/metadata",
        clientIdOrSsoUrl: "https://idp.acme.com/sso",
        ssoEnforced: true,
      });
    });
  });
});
