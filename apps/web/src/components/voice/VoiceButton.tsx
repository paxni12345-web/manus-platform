/**
 * Voice session start/stop button with microphone permission status indicator.
 */

"use client";

import { Mic, MicOff, PhoneOff } from "lucide-react";

import { Button } from "@/components/ui/Button";
import type {
  MicPermissionState,
  VoiceConnectionState,
} from "@/hooks/useVoiceSession";

export interface VoiceButtonProps {
  readonly connectionState: VoiceConnectionState;
  readonly micPermission: MicPermissionState;
  readonly onStart: () => void | Promise<void>;
  readonly onStop: () => void;
}

/** Accessible button to start/stop a duplex voice session and show mic state. */
export function VoiceButton({
  connectionState,
  micPermission,
  onStart,
  onStop,
}: VoiceButtonProps) {
  const isActive =
    connectionState === "connected" ||
    connectionState === "connecting" ||
    connectionState === "reconnecting";

  const statusText =
    micPermission === "denied"
      ? "Microphone permission denied"
      : isActive
        ? "Voice session active"
        : "Microphone ready";

  return (
    <div className="inline-flex items-center gap-2">
      <Button
        size="sm"
        variant={isActive ? "danger" : "primary"}
        leftIcon={
          isActive ? (
            <PhoneOff className="h-4 w-4" />
          ) : micPermission === "denied" ? (
            <MicOff className="h-4 w-4" />
          ) : (
            <Mic className="h-4 w-4" />
          )
        }
        onClick={() => {
          if (isActive) {
            onStop();
          } else {
            void onStart();
          }
        }}
      >
        {isActive ? "Stop Voice" : "Start Voice"}
      </Button>
      <span className="text-xs text-text-muted" data-testid="mic-status">
        {statusText}
      </span>
    </div>
  );
}
