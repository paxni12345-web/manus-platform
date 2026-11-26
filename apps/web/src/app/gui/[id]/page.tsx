/**
 * Single GUI session detail page combining live viewer, step timeline, takeover bar, and macros.
 */

"use client";

import { use, useEffect, useState } from "react";

import { GuiViewer } from "@/components/gui/GuiViewer";
import { type GuiMacro, MacroList } from "@/components/gui/MacroList";
import { SafetyBanner } from "@/components/gui/SafetyBanner";
import { StepTimeline } from "@/components/gui/StepTimeline";
import { TakeoverBar } from "@/components/gui/TakeoverBar";
import { useGuiSession } from "@/hooks/useGuiSession";

interface GuiSessionPageProps {
  readonly params: Promise<{ id: string }>;
}

/** Displays live GUI viewport, safety banner, takeover controls, and step timeline. */
export default function GuiSessionDetailPage({ params }: GuiSessionPageProps) {
  const { id } = use(params);
  const {
    session,
    steps,
    lastAction,
    connectionStatus,
    streamUrl,
    error,
    connect,
    disconnect,
    reconnect,
    triggerTakeover,
  } = useGuiSession(id);

  const [selectedStep, setSelectedStep] = useState<number | null>(null);
  const [macros, setMacros] = useState<GuiMacro[]>([]);

  useEffect(() => {
    void connect();
  }, [connect]);

  const state = session?.state ?? "starting";
  const showSafety = state === "awaiting_approval" || state === "takeover_active";

  return (
    <main className="mx-auto flex max-w-6xl flex-col gap-4 p-6">
      <SafetyBanner
        visible={showSafety}
        reason={state === "takeover_active" ? "takeover_required" : "awaiting_approval"}
        detail={error ?? undefined}
      />

      <TakeoverBar
        state={state}
        reason={session?.takeover_reason ?? null}
        onPause={() => void triggerTakeover("pause")}
        onTakeover={() => void triggerTakeover("takeover", "manual")}
        onResume={() => void triggerTakeover("resume")}
      />

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <GuiViewer
            sessionId={id}
            streamUrl={streamUrl}
            status={connectionStatus}
            lastAction={lastAction}
            onConnect={() => void connect()}
            onDisconnect={disconnect}
            onReconnect={() => void reconnect()}
          />
        </div>

        <aside className="flex flex-col gap-4">
          <StepTimeline
            steps={steps}
            selectedStepIndex={selectedStep}
            onSelectStep={setSelectedStep}
          />
          <MacroList
            macros={macros}
            onDelete={(macroId) =>
              setMacros((prev) => prev.filter((m) => m.id !== macroId))
            }
          />
        </aside>
      </div>
    </main>
  );
}
