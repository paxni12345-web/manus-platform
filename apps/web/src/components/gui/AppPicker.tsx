/**
 * Application allowlist picker with a narrow, least-privilege default selection.
 */

"use client";

import { useState } from "react";

export interface GuiAppOption {
  readonly id: string;
  readonly label: string;
  readonly defaultAllowed?: boolean;
}

export const DEFAULT_GUI_APPS: readonly GuiAppOption[] = [
  { id: "chromium", label: "Chromium Browser", defaultAllowed: true },
  { id: "files", label: "File Manager", defaultAllowed: false },
  { id: "terminal", label: "Terminal", defaultAllowed: false },
  { id: "libreoffice", label: "LibreOffice", defaultAllowed: false },
];

export interface AppPickerProps {
  readonly apps?: readonly GuiAppOption[];
  readonly selectedIds?: readonly string[];
  readonly onChange?: (nextSelected: string[]) => void;
}

/** Renders checkboxes for allowed GUI applications, defaulting to a narrow allowlist. */
export function AppPicker({
  apps = DEFAULT_GUI_APPS,
  selectedIds,
  onChange,
}: AppPickerProps) {
  const [internalSelected, setInternalSelected] = useState<string[]>(() =>
    apps.filter((app) => Boolean(app.defaultAllowed)).map((app) => app.id),
  );

  const activeIds = selectedIds ?? internalSelected;

  const toggleApp = (appId: string) => {
    const next = activeIds.includes(appId)
      ? activeIds.filter((id) => id !== appId)
      : [...activeIds, appId];
    if (selectedIds === undefined) {
      setInternalSelected(next);
    }
    onChange?.(next);
  };

  return (
    <fieldset className="rounded-lg border border-border bg-surface p-3">
      <legend className="px-1 text-xs font-semibold text-text">
        Allowed Applications
      </legend>
      <div className="mt-2 flex flex-col gap-2">
        {apps.map((app) => {
          const checked = activeIds.includes(app.id);
          return (
            <label
              key={app.id}
              className="flex cursor-pointer items-center gap-2 text-xs"
            >
              <input
                type="checkbox"
                checked={checked}
                onChange={() => toggleApp(app.id)}
              />
              <span>{app.label}</span>
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}
