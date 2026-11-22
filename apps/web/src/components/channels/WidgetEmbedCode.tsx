/**
 * Embeddable Web Chat Widget snippet generator with domain allowlist enforcement.
 */

"use client";

import { Globe, Plus, ShieldCheck } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/Button";

export interface WidgetEmbedCodeProps {
  readonly widgetId: string;
  readonly allowedDomains: readonly string[];
  readonly activeDomain?: string;
  readonly onAddDomain: (domain: string) => void;
}

/** Checks if `hostname` is explicitly permitted by `allowedDomains`. */
export function isDomainAllowed(
  hostname: string,
  allowedDomains: readonly string[],
): boolean {
  const target = hostname.trim().toLowerCase();
  if (!target) return false;
  return allowedDomains.some((d) => d.trim().toLowerCase() === target);
}

/** Renders widget embed code and domain allowlist editor. */
export function WidgetEmbedCode({
  widgetId,
  allowedDomains,
  activeDomain,
  onAddDomain,
}: WidgetEmbedCodeProps) {
  const [domainInput, setDomainInput] = useState("");
  const domainAuthorized = activeDomain
    ? isDomainAllowed(activeDomain, allowedDomains)
    : true;

  const snippet = `<script src="https://cdn.manus.local/widget.js" data-widget-id="${widgetId}" async></script>`;

  const handleAdd = () => {
    const cleaned = domainInput.trim().toLowerCase();
    if (!cleaned) return;
    onAddDomain(cleaned);
    setDomainInput("");
  };

  return (
    <section className="space-y-4 rounded-lg border border-border bg-surface p-5">
      <div className="flex items-center gap-2">
        <Globe className="h-4 w-4 text-text-muted" aria-hidden="true" />
        <h3 className="text-sm font-semibold text-text">Web Widget Embed</h3>
      </div>

      {!domainAuthorized && activeDomain && (
        <p role="alert" className="rounded-md bg-rose-500/10 px-3 py-2 text-xs text-rose-500">
          Domain {activeDomain} is not in the allowlist; widget is blocked.
        </p>
      )}

      <pre className="overflow-x-auto rounded-md border border-border bg-surface-muted p-3 text-xs text-text">
        {snippet}
      </pre>

      <div className="flex items-center gap-2">
        <input
          type="text"
          aria-label="Allowed domain"
          value={domainInput}
          onChange={(e) => setDomainInput(e.target.value)}
          placeholder="app.example.com"
          className="h-9 flex-1 rounded-md border border-border bg-surface px-3 text-sm text-text"
        />
        <Button size="sm" leftIcon={<Plus className="h-3.5 w-3.5" />} onClick={handleAdd}>
          Add domain
        </Button>
      </div>

      <ul className="space-y-1 text-xs text-text-muted">
        {allowedDomains.map((d) => (
          <li key={d} className="flex items-center gap-1.5">
            <ShieldCheck className="h-3.5 w-3.5 text-emerald-500" aria-hidden="true" />
            <span>{d}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
