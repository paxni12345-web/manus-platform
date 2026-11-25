/**
 * Organization SSO and SCIM configuration page.
 */

"use client";

import { KeyRound, Shield } from "lucide-react";
import { useState } from "react";

import { NotFoundState } from "@/components/common/NotFoundState";
import {
  SsoSetupWizard,
  type SsoWizardSubmitPayload,
} from "@/components/org/SsoSetupWizard";
import { Button } from "@/components/ui/Button";
import { useFeatureFlag } from "@/hooks/use-feature-flag";
import { useOrg } from "@/hooks/use-org";

/** Enterprise SSO (OIDC/SAML), DNS domain verification, and SCIM provisioning page. */
export default function OrgSsoPage() {
  const enabled = useFeatureFlag("org");
  const { activeOrg } = useOrg({ enabled });
  const [verified, setVerified] = useState<boolean>(false);
  const [scimEndpoint] = useState<string>("/scim/v2");
  const [scimTokenPreview, setScimTokenPreview] = useState<string | null>(null);
  const [txtRecord, setTxtRecord] = useState<{ name: string; value: string } | null>(
    null,
  );

  if (!enabled) {
    return (
      <main className="mx-auto max-w-4xl px-4 py-10">
        <NotFoundState
          title="SSO unavailable"
          description="Organization SSO management is currently disabled."
        />
      </main>
    );
  }

  async function handleSave(payload: SsoWizardSubmitPayload) {
    setTxtRecord({
      name: `_manus-verify.${payload.domain}`,
      value: "manus-sso-verify=pending-dns-check",
    });
    if (activeOrg) {
      await fetch(`/v1/orgs/${activeOrg.id}/sso`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          type: payload.type,
          domain: payload.domain,
          sso_enforced: payload.ssoEnforced,
          config: {
            issuer: payload.issuerOrEntityId,
            client_id: payload.clientIdOrSsoUrl,
          },
        }),
      });
    }
  }

  async function handleVerify(domain: string) {
    if (activeOrg) {
      await fetch(`/v1/orgs/${activeOrg.id}/sso/domain/verify`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ domain, txt_records: [] }),
      });
    }
    setVerified(true);
  }

  function handleRotateScimToken() {
    const suffix = Math.random().toString(36).slice(2, 10);
    setScimTokenPreview(`scim_live_****_${suffix}`);
  }

  return (
    <main className="mx-auto max-w-4xl space-y-6 px-4 py-8">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-semibold text-text">
          <Shield className="h-5 w-5 text-primary" aria-hidden="true" />
          Single Sign-On &amp; SCIM
        </h1>
        <p className="mt-1 text-sm text-text-muted">
          Configure OIDC or SAML 2.0, verify your corporate domain, and manage SCIM
          2.0 directory provisioning.
        </p>
      </div>

      <SsoSetupWizard
        txtRecordName={txtRecord?.name}
        txtRecordValue={txtRecord?.value}
        isDomainVerified={verified}
        onSaveConfig={handleSave}
        onVerifyDomain={handleVerify}
      />

      <section className="space-y-3 rounded-xl border border-border bg-surface p-5">
        <h2 className="flex items-center gap-2 text-sm font-semibold text-text">
          <KeyRound className="h-4 w-4 text-primary" aria-hidden="true" />
          SCIM 2.0 Directory Sync
        </h2>
        <p className="text-xs text-text-muted">
          Base URL: <code className="font-mono text-text">{scimEndpoint}</code>
        </p>
        {scimTokenPreview && (
          <p className="rounded bg-surface-elevated px-3 py-2 font-mono text-xs text-text">
            {scimTokenPreview}
          </p>
        )}
        <Button variant="outline" size="sm" onClick={handleRotateScimToken}>
          Generate SCIM Bearer Token
        </Button>
      </section>
    </main>
  );
}
