/**
 * Accessible modal Dialog primitive re-exported and adapted from @agent/ui.
 */

"use client";

import { Dialog as UiDialog } from "@agent/ui";
import type { ReactNode, RefObject } from "react";

export interface DialogProps {
  readonly open: boolean;
  readonly onOpenChange?: (open: boolean) => void;
  readonly onClose?: () => void;
  readonly title?: ReactNode;
  readonly description?: ReactNode;
  readonly footer?: ReactNode;
  readonly closeLabel?: string;
  readonly initialFocusRef?: RefObject<HTMLElement | null>;
  readonly className?: string;
  readonly children: ReactNode;
}

/** Accessible modal dialog backed by @agent/ui. */
export function Dialog({
  open,
  onOpenChange,
  onClose,
  title = "",
  description,
  footer,
  className,
  children,
}: DialogProps) {
  const handleClose = () => {
    onClose?.();
    onOpenChange?.(false);
  };

  return (
    <UiDialog
      open={open}
      onClose={handleClose}
      title={title}
      description={description}
      footer={footer}
      className={className}
    >
      {children}
    </UiDialog>
  );
}
