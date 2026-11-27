/**
 * Mobile voice conversation screen with background audio, speaker, and Bluetooth routing.
 */

import {
  type MobileAudioRoute,
  useVoiceSession,
} from "./useVoiceSession";

export interface VoiceScreenProps {
  readonly taskId: string;
}

const ROUTES: readonly MobileAudioRoute[] = ["earpiece", "speaker", "bluetooth"];

/** Mobile voice screen managing LiveKit/WebRTC connection and audio output routing. */
export function VoiceScreen({ taskId }: VoiceScreenProps) {
  const {
    connectionState,
    audioRoute,
    backgroundEnabled,
    muted,
    connect,
    disconnect,
    setAudioRoute,
    setBackgroundEnabled,
    toggleMute,
  } = useVoiceSession({ taskId });

  const isConnected = connectionState === "connected";

  return (
    <section aria-label="Mobile voice screen">
      <p>Status: {connectionState}</p>
      <p>Audio route: {audioRoute}</p>

      <div>
        <button
          type="button"
          onClick={() => {
            if (isConnected) {
              disconnect();
            } else {
              void connect();
            }
          }}
        >
          {isConnected ? "End Call" : "Start Call"}
        </button>

        <button type="button" onClick={toggleMute}>
          {muted ? "Unmute" : "Mute"}
        </button>
      </div>

      <div>
        {ROUTES.map((route) => (
          <button
            key={route}
            type="button"
            aria-pressed={audioRoute === route}
            onClick={() => setAudioRoute(route)}
          >
            {route}
          </button>
        ))}
      </div>

      <label>
        <input
          type="checkbox"
          checked={backgroundEnabled}
          onChange={(e) =>
            setBackgroundEnabled(Boolean((e.target as { checked?: boolean }).checked))
          }
        />
        Keep audio active in background
      </label>
    </section>
  );
}
