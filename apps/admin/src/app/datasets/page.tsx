"use client";

import React, { useState } from "react";

interface DatasetSummary {
  readonly id: string;
  readonly name: string;
  readonly version: string;
  readonly row_count: number;
  readonly consent_scope: string;
  readonly card_markdown: string;
}

const INITIAL_DATASETS: DatasetSummary[] = [
  {
    id: "ds-1",
    name: "thai-assistant-sft",
    version: "v1.0.0",
    row_count: 1240,
    consent_scope: "training_redacted",
    card_markdown:
      "# Dataset Card: thai-assistant-sft (v1.0.0)\n\n" +
      "## Provenance\nRedacted production trajectories (ap-southeast-1)\n\n" +
      "## Consent\nAllowed scopes: training_redacted\n\n" +
      "## Limitations\n- Thai & English only; no medical/legal advice",
  },
];

/** Admin console for listing, creating, and inspecting versioned datasets and cards. */
export default function AdminDatasetsPage() {
  const [datasets, setDatasets] = useState<DatasetSummary[]>(INITIAL_DATASETS);
  const [selectedId, setSelectedId] = useState<string>(INITIAL_DATASETS[0]?.id ?? "");
  const [name, setName] = useState("");
  const [version, setVersion] = useState("v1.0.0");
  const [consentScope, setConsentScope] = useState("training_redacted");

  const selected = datasets.find((d) => d.id === selectedId) ?? datasets[0];

  const handleCreate = () => {
    const trimmed = name.trim();
    if (!trimmed) return;
    const id = `ds-${datasets.length + 1}`;
    const created: DatasetSummary = {
      id,
      name: trimmed,
      version: version.trim() || "v1.0.0",
      row_count: 0,
      consent_scope: consentScope,
      card_markdown:
        `# Dataset Card: ${trimmed} (${version.trim() || "v1.0.0"})\n\n` +
        `## Provenance\nPending build from consented trajectories\n\n` +
        `## Consent\nAllowed scopes: ${consentScope}\n\n` +
        `## Limitations\n- Pending quality & decontamination pass`,
    };
    setDatasets((prev) => [created, ...prev]);
    setSelectedId(id);
    setName("");
  };

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-bold text-text">Datasets & Governance Cards</h1>
        <p className="text-sm text-text-muted">
          Create versioned training datasets, inspect consent scopes, and review dataset cards.
        </p>
      </header>

      <section className="flex flex-wrap gap-3 rounded border border-border bg-surface p-4">
        <input
          type="text"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Dataset name (e.g. tool-use-sft)"
          className="rounded border border-border bg-background px-3 py-1.5 text-sm text-text"
        />
        <input
          type="text"
          value={version}
          onChange={(e) => setVersion(e.target.value)}
          placeholder="Version"
          className="w-28 rounded border border-border bg-background px-3 py-1.5 text-sm text-text"
        />
        <select
          value={consentScope}
          onChange={(e) => setConsentScope(e.target.value)}
          className="rounded border border-border bg-background px-3 py-1.5 text-sm text-text"
        >
          <option value="training_redacted">training_redacted</option>
          <option value="research_internal">research_internal</option>
        </select>
        <button
          type="button"
          onClick={handleCreate}
          className="rounded bg-primary px-4 py-1.5 text-sm font-medium text-white"
        >
          Create Dataset
        </button>
      </section>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <section className="rounded border border-border bg-surface p-4">
          <h2 className="mb-3 text-sm font-semibold text-text">Registered Datasets</h2>
          <ul className="space-y-2">
            {datasets.map((ds) => (
              <li key={ds.id}>
                <button
                  type="button"
                  onClick={() => setSelectedId(ds.id)}
                  className={`flex w-full items-center justify-between rounded border px-3 py-2 text-left text-sm ${
                    selected?.id === ds.id
                      ? "border-primary bg-background font-semibold"
                      : "border-border"
                  }`}
                >
                  <span>
                    {ds.name} ({ds.version})
                  </span>
                  <span className="text-xs text-text-muted">
                    {ds.row_count} rows · {ds.consent_scope}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </section>

        <section className="rounded border border-border bg-surface p-4">
          <h2 className="mb-3 text-sm font-semibold text-text">Dataset Card</h2>
          {selected ? (
            <pre className="whitespace-pre-wrap rounded bg-background p-3 text-xs text-text">
              {selected.card_markdown}
            </pre>
          ) : (
            <p className="text-xs text-text-muted">Select a dataset to inspect its card.</p>
          )}
        </section>
      </div>
    </div>
  );
}
