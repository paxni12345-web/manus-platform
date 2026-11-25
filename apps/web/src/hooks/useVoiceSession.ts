/**
 * Hook managing duplex WebRTC voice session, mic permission, consent, and reconnects.
 */

"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export type RecordingConsentStatus = "denied" | "granted" | "revoked";
export type MicPermissionState = "prompt" | "granted" | "denied";
export type VoiceConnectionState =
  | "idle"
  | "connecting"
  | "connected"
  | "reconnecting"
  | "disconnected"
  | "error";

export interface VoiceSessionTokenResponse {
  readonly session_id: string;
  readonly webrtc_token: string;
  readonly recording_active: boolean;
}

export interface UseVoiceSessionOptions {
  readonly taskId: string;
  readonly lang?: string;
  readonly maxReconnectAttempts?: number;
  readonly createSession?: (params: {
    taskId: string;
    lang: string;
    consent: RecordingConsentStatus;
    recordAudio: boolean;
  }) => Promise<VoiceSessionTokenResponse>;
}

export interface UseVoiceSessionResult {
  readonly sessionId: string | null;
  readonly connectionState: VoiceConnectionState;
  readonly micPermission: MicPermissionState;
  readonly consent: RecordingConsentStatus;
  readonly recordingActive: boolean;
  readonly muted: boolean;
  readonly error: string | null;
  readonly requestMicPermission: () => Promise<MicPermissionState>;
  readonly setConsent: (next: RecordingConsentStatus) => void;
  readonly startSession: (recordAudio?: boolean) => Promise<void>;
  readonly stopSession: () => void;
  readonly reconnect: () => Promise<void>;
  readonly toggleMute: () => void;
}

export function useVoiceSession({
  taskId,
  lang = "th",
  maxReconnectAttempts = 3,
  createSession,
}: UseVoiceSessionOptions): UseVoiceSessionResult {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [connectionState, setConnectionState] =
    useState<VoiceConnectionState>("idle");
  const [micPermission, setMicPermission] =
    useState<MicPermissionState>("prompt");
  const [consent, setConsent] = useState<RecordingConsentStatus>("denied");
  const [recordingActive, setRecordingActive] = useState(false);
  const [muted, setMuted] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const streamRef = useRef<MediaStream | null>(null);
  const reconnectCountRef = useRef(0);

  const stopMediaTracks = useCallback(() => {
    if (streamRef.current) {
      for (const track of streamRef.current.getTracks()) {
        track.stop();
      }
      streamRef.current = null;
    }
  }, []);

  useEffect(() => stopMediaTracks, [stopMediaTracks]);

  const requestMicPermission = useCallback(async (): Promise<MicPermissionState> => {
    if (
      typeof navigator === "undefined" ||
      !navigator.mediaDevices ||
      typeof navigator.mediaDevices.getUserMedia !== "function"
    ) {
      setMicPermission("denied");
      setError("Microphone API is unavailable in this browser.");
      return "denied";
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      setMicPermission("granted");
      setError(null);
      return "granted";
    } catch {
      setMicPermission("denied");
      setError("Microphone permission denied.");
      return "denied";
    }
  }, []);

  const startSession = useCallback(
    async (recordAudio = false) => {
      setConnectionState("connecting");
      setError(null);
      const perm =
        micPermission === "granted" ? "granted" : await requestMicPermission();
      if (perm !== "granted") {
        setConnectionState("error");
        return;
      }

      const effectiveRecord = recordAudio && consent === "granted";
      try {
        const result = createSession
          ? await createSession({
              taskId,
              lang,
              consent,
              recordAudio: effectiveRecord,
            })
          : {
              session_id: `vs_${taskId}`,
              webrtc_token: "rtc.local",
              recording_active: effectiveRecord,
            };
        setSessionId(result.session_id);
        setRecordingActive(result.recording_active);
        reconnectCountRef.current = 0;
        setConnectionState("connected");
      } catch (err) {
        setConnectionState("error");
        setError(err instanceof Error ? err.message : "Failed to connect voice session.");
      }
    },
    [consent, createSession, lang, micPermission, requestMicPermission, taskId],
  );

  const stopSession = useCallback(() => {
    stopMediaTracks();
    setRecordingActive(false);
    setConnectionState("disconnected");
  }, [stopMediaTracks]);

  const reconnect = useCallback(async () => {
    if (reconnectCountRef.current >= maxReconnectAttempts) {
      setConnectionState("error");
      setError("Maximum reconnect attempts reached.");
      return;
    }
    reconnectCountRef.current += 1;
    setConnectionState("reconnecting");
    await startSession(recordingActive);
  }, [maxReconnectAttempts, recordingActive, startSession]);

  const toggleMute = useCallback(() => {
    setMuted((prev) => {
      const next = !prev;
      if (streamRef.current) {
        for (const track of streamRef.current.getAudioTracks()) {
          track.enabled = !next;
        }
      }
      return next;
    });
  }, []);

  return {
    sessionId,
    connectionState,
    micPermission,
    consent,
    recordingActive,
    muted,
    error,
    requestMicPermission,
    setConsent,
    startSession,
    stopSession,
    reconnect,
    toggleMute,
  };
}
