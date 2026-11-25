/**
 * Organization audit log page with filtering and CSV/JSON export.
 */

"use client";

import { Download, FileText } from "lucide-react";
import { useState } from "react";

import { NotFoundState } from "@/components/common/NotFoundState";
import { type AuditLogEntry, AuditTable } from "@/components/org/AuditTable";
import { Button } from "@/components/ui/Button";
import { useFeatureFlag } from "@/hooks/use-feature-flag";
import { useOrg } from "@/hooks/use-org";

const INITIAL_ENTRIES: readonly AuditLogEntry[] = [];

/** Organization security audit trail page with filtering and CSV/JSON export. */
export default function OrgAuditPage() {
  const enabled = useFeatureFlag("org");
  const { activeOrg } = useOrg({ enabled });
  const [entries] = useState<readonly AuditLogEntry[]>(INITIAL_ENTRIES);
  const [exportFormat, setExportFormat] = useState<"csv" | "json">("csv");
  const [exportStatus, setExportStatus] = useState<string | null>(null);

  if (!enabled) {
    return (
      <main className="mx-auto max-w-5xl px-4 py-10">
        <NotFoundState
          title="Audit log unavailable"
          description="Organization audit logging is currently disabled."
        />
      </main>
    );
  }

  function handleExport() {
    const content =
      exportFormat === "json"
        ? JSON.stringify(entries, null, 2)
        : [
            "id,actor,action,target,ip,created_at",
            ...entries.map(
              (r) =>
                `${r.id},${r.actor},${r.action},${r.target},${r.ip ?? ""},${r.created_at}`,
            ),
          ].join("\n");
    const blob = new Blob([content], {
      type: exportFormat === "json" ? "application/json" : "text/csv",
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `audit-${activeOrg?.slug ?? "org"}.${exportFormat}`;
    link.click();
    URL.revokeObjectURL(url);
    setExportStatus(`Exported ${entries.length} records as ${exportFormat.toUpperCase()}.`);
  }

  return (
    <main className="mx-auto max-w-5xl space-y-6 px-4 py-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-semibold text-text">
            <FileText className="h-5 w-5 text-primary" aria-hidden="true" />
            Audit Log
          </h1>
          <p className="mt-1 text-sm text-text-muted">
            Immutable security and administrative event trail for{" "}
            {activeOrg?.name ?? "your organization"}.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <select
            aria-label="Export format"
            value={exportFormat}
            onChange={(e) => setExportFormat(e.target.value as "csv" | "json")}
            className="h-9 rounded-md border border-border bg-surface px-2.5 text-xs text-text"
          >
            <option value="csv">CSV</option>
            <option value="json">JSON</option>
          </select>
          <Button variant="outline" size="sm" onClick={handleExport}>
            <Download className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
            Export
          </Button>
        </div>
      </div>

      {exportStatus && (
        <p role="status" className="text-xs text-primary">
          {exportStatus}
        </p>
      )}

      <AuditTable entries={entries} />
    </main>
  );
}
