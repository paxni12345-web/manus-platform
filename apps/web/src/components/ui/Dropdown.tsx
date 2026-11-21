/**
 * Accessible Dropdown menu primitive re-exported and adapted from @agent/ui.
 */

"use client";

import {
  Dropdown as UiDropdown,
  type DropdownItem as UiDropdownItem,
} from "@agent/ui";
import type { ReactNode } from "react";

export interface DropdownItem {
  readonly id: string;
  readonly label: ReactNode;
  readonly icon?: ReactNode;
  readonly disabled?: boolean;
  readonly danger?: boolean;
  readonly onSelect?: () => void;
}

export interface DropdownProps {
  readonly triggerLabel: ReactNode;
  readonly items: readonly DropdownItem[];
  readonly align?: "start" | "end";
  readonly menuLabel?: string;
  readonly onSelect?: (id: string) => void;
  readonly disabled?: boolean;
  readonly className?: string;
  readonly triggerClassName?: string;
}

/** Accessible dropdown menu backed by @agent/ui. */
export function Dropdown({
  triggerLabel,
  items,
  align = "end",
  onSelect,
  disabled = false,
  className,
}: DropdownProps) {
  const mappedItems: UiDropdownItem[] = items.map((item) => ({
    id: item.id,
    label: item.label,
    icon: item.icon,
    disabled: item.disabled,
    danger: item.danger,
    onSelect: () => {
      item.onSelect?.();
      onSelect?.(item.id);
    },
  }));

  return (
    <UiDropdown
      label={triggerLabel}
      items={mappedItems}
      align={align}
      disabled={disabled}
      className={className}
    />
  );
}
