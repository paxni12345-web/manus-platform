/**
 * Transcript viewer with search, download, and permanent delete actions.
 */

"use client";

import { Download, Search, Trash2 } from "lucide-react";
import { useMemo, useState } from "react";

import { Button } from "@/components/ui/Button";

export interface TranscriptItem {
  readonly id: string;
  readonly speaker: string;
  readonly text: string;
  readonly ts: string;
}

export interface TranscriptPanelProps {
  readonly sessionId: string;
  readonly transcripts: readonly TranscriptItem[];
  readonly onDeleteAll: (sessionId: string) => void | Promise<void>;
  readonly onDownload?: (sessionId: string, content: string) => void;
}

/** Displays voice transcripts with search, export, and deletion controls. */
export function TranscriptPanel({
  sessionId,
  transcripts,
  onDeleteAll,
  onDownload,
}: TranscriptPanelProps) {
  const [query, setQuery] = useState("");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return transcripts;
    return transcripts.filter(
      (t) =>
        t.text.toLowerCase().includes(q) || t.speaker.toLowerCase().includes(q),
    );
  }, [query, transcripts]);

  const handleDownload = () => {
    const text = transcripts
      .map((t) => `[${t.ts}] ${t.speaker}: ${t.text}`)
      .join("\n");
    if (onDownload) {
      onDownload(sessionId, text);
      return;
    }
    if (typeof Blob !== "undefined" && typeof URL.createObjectURL === "function") {
      const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `transcript-${sessionId}.txt`;
      a.click();
      URL.revokeObjectURL(url);
    }
  };

  return (
    <section
      aria-label="Transcript panel"
      className="flex flex-col gap-3 rounded-lg border border-border bg-surface p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="relative flex-1 min-w-44">
          <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-text-muted" />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search transcripts..."
            aria-label="Search transcripts"
            className="w-full rounded-md border border-border bg-surface py-1.5 pl-8 pr-3 text-sm text-text"
          />
        </div>
        <div className="flex items-center gap-2">
          <Button
            size="sm"
            variant="ghost"
            leftIcon={<Download className="h-3.5 w-3.5" />}
            onClick={handleDownload}
            disabled={transcripts.length === 0}
          >
            Download
          </Button>
          <Button
            size="sm"
            variant="danger"
            leftIcon={<Trash2 className="h-3.5 w-3.5" />}
            onClick={() => void onDeleteAll(sessionId)}
            disabled={transcripts.length === 0}
          >
            Delete
          </Button>
        </div>
      </div>

      {filtered.length === 0 ? (
        <p className="text-xs text-text-muted">No transcripts available.</p>
      ) : (
        <ul className="flex max-h-64 flex-col gap-2 overflow-y-auto text-sm">
          {filtered.map((item) => (
            <li
              key={item.id}
              className="rounded-md border border-border/60 px-3 py-2"
            >
              <span className="mr-2 font-semibold text-text">{item.speaker}:</span>
              <span className="text-text-muted">{item.text}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
