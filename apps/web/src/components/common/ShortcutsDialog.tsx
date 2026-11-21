/**
 * Keyboard shortcuts reference modal dialog.
 *
 * Purpose: Display available global keyboard shortcuts in an accessible Dialog.
 */

"use client";

import { Keyboard } from "lucide-react";

import { Dialog } from "@/components/ui/Dialog";

export interface ShortcutItem {
  readonly keys: string;
  readonly description: string;
}

const DEFAULT_SHORTCUTS: readonly ShortcutItem[] = [
  { keys: "Cmd / Ctrl + K", description: "Open command palette" },
  { keys: "Cmd / Ctrl + N", description: "Create new task" },
  { keys: "?", description: "Show keyboard shortcuts" },
  { keys: "Esc", description: "Close active dialog or panel" },
];

export interface ShortcutsDialogProps {
  readonly open: boolean;
  readonly onOpenChange: (open: boolean) => void;
  readonly shortcuts?: readonly ShortcutItem[];
}

/** Accessible dialog listing keyboard shortcuts. */
export function ShortcutsDialog({
  open,
  onOpenChange,
  shortcuts = DEFAULT_SHORTCUTS,
}: ShortcutsDialogProps) {
  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title={
        <span className="inline-flex items-center gap-2">
          <Keyboard className="h-4 w-4" aria-hidden="true" />
          Keyboard shortcuts
        </span>
      }
      description="Quick navigation and productivity shortcuts."
    >
      <ul className="divide-y divide-border">
        {shortcuts.map((item) => (
          <li key={item.keys} className="flex items-center justify-between gap-4 py-2.5 text-sm">
            <span className="text-text-muted">{item.description}</span>
            <kbd className="rounded border border-border bg-surface-elevated px-2 py-0.5 font-mono text-xs text-text">
              {item.keys}
            </kbd>
          </li>
        ))}
      </ul>
    </Dialog>
  );
}
