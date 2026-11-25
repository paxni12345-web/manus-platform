/**
 * Mobile LiveKit/WebRTC voice session hook supporting audio routing & background mode.
 */

import { useCallback, useState } from "react";

export type MobileAudioRoute = "earpiece" | "speaker" | "bluetooth";
export type MobileConnectionState =
  | "idle"
  | "connecting"
  | "connected"
  | "disconnected"
  | "error";

export interface UseMobileVoiceSessionOptions {
  readonly taskId: string;
  readonly connectRoom?: (taskId: string) => Promise<{ sessionId: string }>;
}

export interface UseMobileVoiceSessionResult {
  readonly sessionId: string | null;
  readonly connectionState: MobileConnectionState;
  readonly audioRoute: MobileAudioRoute;
  readonly backgroundEnabled: boolean;
  readonly muted: boolean;
  readonly connect: () => Promise<void>;
  readonly disconnect: () => void;
  readonly setAudioRoute: (route: MobileAudioRoute) => void;
  readonly setBackgroundEnabled: (enabled: boolean) => void;
  readonly toggleMute: () => void;
}

export function useVoiceSession({
  taskId,
  connectRoom,
}: UseMobileVoiceSessionOptions): UseMobileVoiceSessionResult {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [connectionState, setConnectionState] =
    useState<MobileConnectionState>("idle");
  const [audioRoute, setAudioRoute] = useState<MobileAudioRoute>("speaker");
  const [backgroundEnabled, setBackgroundEnabled] = useState(true);
  const [muted, setMuted] = useState(false);

  const connect = useCallback(async () => {
    setConnectionState("connecting");
    try {
      const res = connectRoom
        ? await connectRoom(taskId)
        : { sessionId: `mobile_${taskId}` };
      setSessionId(res.sessionId);
      setConnectionState("connected");
    } catch {
      setConnectionState("error");
    }
  }, [connectRoom, taskId]);

  const disconnect = useCallback(() => {
    setConnectionState("disconnected");
  }, []);

  const toggleMute = useCallback(() => {
    setMuted((prev) => !prev);
  }, []);

  return {
    sessionId,
    connectionState,
    audioRoute,
    backgroundEnabled,
    muted,
    connect,
    disconnect,
    setAudioRoute,
    setBackgroundEnabled,
    toggleMute,
  };
}
