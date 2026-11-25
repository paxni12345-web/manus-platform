/**
 * Multi-step SSO setup wizard for configuring OIDC/SAML, verifying DNS TXT, and enforcing SSO.
 *
 * Constraints: Strict TypeScript (zero `any`), <= 300 LOC.
 */

"use client";

import { CheckCircle2, Globe, KeyRound, ShieldCheck } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/Button";

export type SsoProviderType = "oidc" | "saml";

export interface SsoWizardSubmitPayload {
  readonly type: SsoProviderType;
  readonly domain: string;
  readonly issuerOrEntityId: string;
  readonly clientIdOrSsoUrl: string;
  readonly ssoEnforced: boolean;
}

export interface SsoSetupWizardProps {
  readonly initialDomain?: string;
  readonly txtRecordName?: string;
  readonly txtRecordValue?: string;
  readonly isDomainVerified?: boolean;
  readonly onSaveConfig?: (payload: SsoWizardSubmitPayload) => Promise<void> | void;
  readonly onVerifyDomain?: (domain: string) => Promise<void> | void;
}

const STEPS = ["Provider", "Credentials", "Domain & Enforce"] as const;

/** Step-by-step enterprise SSO setup wizard (OIDC / SAML). */
export function SsoSetupWizard({
  initialDomain = "",
  txtRecordName,
  txtRecordValue,
  isDomainVerified = false,
  onSaveConfig,
  onVerifyDomain,
}: SsoSetupWizardProps) {
  const [step, setStep] = useState<number>(0);
  const [providerType, setProviderType] = useState<SsoProviderType>("oidc");
  const [domain, setDomain] = useState<string>(initialDomain);
  const [issuerOrEntityId, setIssuerOrEntityId] = useState<string>("");
  const [clientIdOrSsoUrl, setClientIdOrSsoUrl] = useState<string>("");
  const [ssoEnforced, setSsoEnforced] = useState<boolean>(false);
  const [isSaving, setIsSaving] = useState<boolean>(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const canProceedStep0 = providerType === "oidc" || providerType === "saml";
  const canProceedStep1 =
    domain.trim().length > 2 &&
    issuerOrEntityId.trim().length > 0 &&
    clientIdOrSsoUrl.trim().length > 0;

  async function handleSave() {
    setIsSaving(true);
    setStatusMessage(null);
    try {
      await onSaveConfig?.({
        type: providerType,
        domain: domain.trim().toLowerCase(),
        issuerOrEntityId: issuerOrEntityId.trim(),
        clientIdOrSsoUrl: clientIdOrSsoUrl.trim(),
        ssoEnforced,
      });
      setStatusMessage("SSO configuration saved.");
    } finally {
      setIsSaving(false);
    }
  }

  async function handleVerify() {
    setIsSaving(true);
    setStatusMessage(null);
    try {
      await onVerifyDomain?.(domain.trim().toLowerCase());
      setStatusMessage("Domain verification requested.");
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <section
      aria-label="SSO setup wizard"
      className="space-y-5 rounded-xl border border-border bg-surface p-5"
    >
      <ol className="flex flex-wrap items-center gap-3 border-b border-border pb-4">
        {STEPS.map((label, idx) => (
          <li
            key={label}
            aria-current={step === idx ? "step" : undefined}
            className={`flex items-center gap-2 text-xs font-medium ${
              step === idx
                ? "text-primary"
                : idx < step
                  ? "text-text"
                  : "text-text-muted"
            }`}
          >
            <span className="flex h-5 w-5 items-center justify-center rounded-full border border-current text-[11px]">
              {idx + 1}
            </span>
            <span>{label}</span>
          </li>
        ))}
      </ol>

      {step === 0 && (
        <div className="space-y-3">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-text">
            <KeyRound className="h-4 w-4 text-primary" aria-hidden="true" />
            Choose identity protocol
          </h2>
          <div className="grid gap-3 sm:grid-cols-2">
            {(["oidc", "saml"] as const).map((kind) => (
              <button
                key={kind}
                type="button"
                aria-pressed={providerType === kind}
                onClick={() => setProviderType(kind)}
                className={`rounded-lg border p-3 text-left text-sm transition-colors ${
                  providerType === kind
                    ? "border-primary bg-primary/10 text-text"
                    : "border-border bg-surface-elevated text-text-muted"
                }`}
              >
                <div className="font-semibold uppercase">{kind}</div>
                <div className="mt-1 text-xs">
                  {kind === "oidc"
                    ? "OpenID Connect with PKCE and JWKS verification"
                    : "SAML 2.0 Service Provider with X.509 signature checks"}
                </div>
              </button>
            ))}
          </div>
          <div className="flex justify-end">
            <Button
              size="sm"
              disabled={!canProceedStep0}
              onClick={() => setStep(1)}
            >
              Next: Credentials
            </Button>
          </div>
        </div>
      )}

      {step === 1 && (
        <div className="space-y-3">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-text">
            <Globe className="h-4 w-4 text-primary" aria-hidden="true" />
            Configure {providerType.toUpperCase()} settings
          </h2>
          <div className="space-y-2">
            <label className="block text-xs font-medium text-text">
              Corporate domain
              <input
                type="text"
                value={domain}
                onChange={(e) => setDomain(e.target.value)}
                placeholder="acme.com"
                className="mt-1 w-full rounded-md border border-border bg-bg px-3 py-1.5 text-sm text-text"
              />
            </label>
            <label className="block text-xs font-medium text-text">
              {providerType === "oidc" ? "OIDC Issuer URL" : "IdP Entity ID"}
              <input
                type="text"
                value={issuerOrEntityId}
                onChange={(e) => setIssuerOrEntityId(e.target.value)}
                placeholder="https://idp.acme.com"
                className="mt-1 w-full rounded-md border border-border bg-bg px-3 py-1.5 text-sm text-text"
              />
            </label>
            <label className="block text-xs font-medium text-text">
              {providerType === "oidc" ? "Client ID" : "IdP SSO URL"}
              <input
                type="text"
                value={clientIdOrSsoUrl}
                onChange={(e) => setClientIdOrSsoUrl(e.target.value)}
                placeholder={
                  providerType === "oidc"
                    ? "manus-oidc-client"
                    : "https://idp.acme.com/sso/saml"
                }
                className="mt-1 w-full rounded-md border border-border bg-bg px-3 py-1.5 text-sm text-text"
              />
            </label>
          </div>
          <div className="flex justify-between">
            <Button variant="outline" size="sm" onClick={() => setStep(0)}>
              Back
            </Button>
            <Button
              size="sm"
              disabled={!canProceedStep1}
              onClick={() => setStep(2)}
            >
              Next: Verify Domain
            </Button>
          </div>
        </div>
      )}

      {step === 2 && (
        <div className="space-y-4">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-text">
            <ShieldCheck className="h-4 w-4 text-primary" aria-hidden="true" />
            Domain verification &amp; enforcement
          </h2>
          <div className="rounded-lg border border-border bg-surface-elevated p-3 text-xs">
            <div className="font-medium text-text">DNS TXT Record</div>
            <div className="mt-1 font-mono text-text-muted">
              {txtRecordName ?? `_manus-verify.${domain || "example.com"}`} ={" "}
              {txtRecordValue ?? "manus-sso-verify=<pending>"}
            </div>
            {isDomainVerified && (
              <div className="mt-2 flex items-center gap-1 text-emerald-500">
                <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                Domain verified
              </div>
            )}
          </div>

          <label className="flex items-center gap-2 text-xs text-text">
            <input
              type="checkbox"
              checked={ssoEnforced}
              onChange={(e) => setSsoEnforced(e.target.checked)}
            />
            Enforce SSO for all members (owners retain break-glass access)
          </label>

          {statusMessage && (
            <p role="status" className="text-xs text-primary">
              {statusMessage}
            </p>
          )}

          <div className="flex flex-wrap justify-between gap-2">
            <Button variant="outline" size="sm" onClick={() => setStep(1)}>
              Back
            </Button>
            <div className="flex gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={isSaving || !domain.trim()}
                onClick={handleVerify}
              >
                Verify DNS TXT
              </Button>
              <Button size="sm" disabled={isSaving} onClick={handleSave}>
                Save SSO Configuration
              </Button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
