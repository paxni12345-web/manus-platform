/**
 * Explicit recording consent dialog allowing non-recorded voice usage if declined.
 */

"use client";

import { Button } from "@/components/ui/Button";
import { Dialog } from "@/components/ui/Dialog";

export interface ConsentDialogProps {
  readonly open: boolean;
  readonly onGrantRecording: () => void;
  readonly onUseWithoutRecording: () => void;
  readonly onClose: () => void;
}

/** Prompts the user for audio recording consent before starting a recorded session. */
export function ConsentDialog({
  open,
  onGrantRecording,
  onUseWithoutRecording,
  onClose,
}: ConsentDialogProps) {
  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Voice Recording Consent"
      description="Choose whether audio from this voice session may be recorded and stored."
      footer={
        <div className="flex flex-wrap justify-end gap-2">
          <Button size="sm" variant="ghost" onClick={onUseWithoutRecording}>
            Use without recording
          </Button>
          <Button size="sm" variant="primary" onClick={onGrantRecording}>
            Allow recording
          </Button>
        </div>
      }
    >
      <p className="text-sm text-text-muted">
        If you decline recording, you can still speak with the assistant in real
        time; audio will not be saved.
      </p>
    </Dialog>
  );
}
