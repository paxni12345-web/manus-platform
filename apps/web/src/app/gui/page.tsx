/**
 * GUI Sessions list page displaying active and historical sandboxed GUI sessions.
 */

"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { AppPicker } from "@/components/gui/AppPicker";
import type { GuiSessionDetail } from "@/hooks/useGuiSession";
import { apiClient } from "@/lib/api-client";

interface GuiSessionListResponse {
  readonly items: readonly GuiSessionDetail[];
  readonly count: number;
}

/** Lists GUI sessions and lets operators configure allowed desktop applications. */
export default function GuiSessionsPage() {
  const [sessions, setSessions] = useState<readonly GuiSessionDetail[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    apiClient
      .request<GuiSessionListResponse>("/gui-sessions")
      .then((res) => {
        if (active) {
          setSessions(res.items);
          setLoading(false);
        }
      })
      .catch((err: unknown) => {
        if (active) {
          setError(err instanceof Error ? err.message : "Failed to load sessions");
          setLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <main className="mx-auto flex max-w-5xl flex-col gap-6 p-6">
      <header className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold">GUI Sessions</h1>
          <p className="text-sm text-text-muted">
            Monitor live desktop/mobile agent sessions and take over sensitive steps.
          </p>
        </div>
      </header>

      <div className="grid gap-6 md:grid-cols-3">
        <section className="md:col-span-2">
          {loading ? (
            <p className="text-sm text-text-muted">Loading GUI sessions...</p>
          ) : error ? (
            <p className="text-sm text-red-500">{error}</p>
          ) : sessions.length === 0 ? (
            <div className="rounded-lg border border-border p-6 text-sm text-text-muted">
              No GUI sessions found.
            </div>
          ) : (
            <ul className="flex flex-col gap-3">
              {sessions.map((s) => (
                <li
                  key={s.id}
                  className="flex items-center justify-between rounded-lg border border-border bg-surface p-4 text-sm"
                >
                  <div>
                    <div className="font-medium">Session {s.id}</div>
                    <div className="text-xs text-text-muted">
                      Task {s.task_id} · {s.env_kind} · {s.state}
                    </div>
                  </div>
                  <Link
                    href={`/gui/${s.id}`}
                    className="rounded bg-primary px-3 py-1.5 text-xs font-medium text-white"
                  >
                    Open
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>

        <aside>
          <AppPicker />
        </aside>
      </div>
    </main>
  );
}
