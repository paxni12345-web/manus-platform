/**
 * Dedicated live browser takeover page gated behind the `takeover` feature flag.
 *
 * Purpose: Provide a focused human-in-the-loop browser control view at `/tasks/[id]/takeover`.
 * Constraints: Zero `any`, <= 280 LOC, gated behind `isFeatureEnabled("takeover")` (default-OFF).
 */

"use client";

import { ArrowLeft, ShieldOff } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";

import { TakeoverPanel } from "@/components/computer/TakeoverPanel";
import { Button } from "@/components/ui/Button";
import { useTakeover } from "@/hooks/use-takeover";
import { isFeatureEnabled } from "@/lib/feature-flags";

/** Live browser takeover route (`/tasks/[id]/takeover`), gated by `takeover` flag. */
export default function TaskTakeoverPage() {
  const params = useParams<{ id: string }>();
  const taskId = typeof params?.id === "string" ? params.id : "";
  const enabled = isFeatureEnabled("takeover");
  const { connected, frame, error, startTakeover, releaseTakeover, sendInput } =
    useTakeover(taskId);

  if (!enabled) {
    return (
      <main className="mx-auto flex min-h-[60vh] max-w-xl flex-col items-center justify-center gap-4 p-6 text-center text-text">
        <div className="flex h-12 w-12 items-center justify-center rounded-full bg-surface-elevated text-text-muted">
          <ShieldOff className="h-6 w-6" aria-hidden="true" />
        </div>
        <h1 className="text-lg font-semibold">Live takeover is disabled</h1>
        <p className="text-sm text-text-muted">
          The interactive browser takeover feature is currently turned off for this workspace.
        </p>
        <Link href={taskId ? `/tasks/${taskId}` : "/"}>
          <Button variant="outline" leftIcon={<ArrowLeft className="h-4 w-4" />}>
            Back to task
          </Button>
        </Link>
      </main>
    );
  }

  return (
    <main className="mx-auto flex max-w-5xl flex-col gap-4 p-6 text-text">
      <div className="flex items-center justify-between gap-3">
        <Link href={taskId ? `/tasks/${taskId}` : "/"}>
          <Button variant="ghost" size="sm" leftIcon={<ArrowLeft className="h-4 w-4" />}>
            Back to task
          </Button>
        </Link>
        <span className="font-mono text-xs text-text-muted">Task: {taskId}</span>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger"
        >
          {error.message}
        </div>
      )}

      <TakeoverPanel
        taskId={taskId}
        reason="Take control to complete authentication, CAPTCHA, or manual browser steps."
        connected={connected}
        frame={frame}
        onTakeControl={async () => {
          await startTakeover();
        }}
        onReleaseControl={releaseTakeover}
        onInput={(ev) => {
          sendInput(ev);
        }}
      />
    </main>
  );
}
