/**
 * Saved GUI macro list supporting play, variable binding, and deletion.
 */

"use client";

import { useState } from "react";

export interface GuiMacro {
  readonly id: string;
  readonly name: string;
  readonly variables: readonly string[];
  readonly stepCount: number;
}

export interface MacroListProps {
  readonly macros: readonly GuiMacro[];
  readonly onPlay?: (macroId: string, vars: Record<string, string>) => void;
  readonly onDelete?: (macroId: string) => void;
}

/** Displays recorded GUI macros with variable inputs, Play, and Delete actions. */
export function MacroList({ macros, onPlay, onDelete }: MacroListProps) {
  const [varValues, setVarValues] = useState<Record<string, Record<string, string>>>(
    {},
  );

  if (macros.length === 0) {
    return (
      <div className="rounded-lg border border-border p-3 text-xs text-text-muted">
        No saved macros.
      </div>
    );
  }

  const updateVar = (macroId: string, key: string, value: string) => {
    setVarValues((prev) => ({
      ...prev,
      [macroId]: { ...(prev[macroId] ?? {}), [key]: value },
    }));
  };

  return (
    <ul aria-label="Saved GUI Macros" className="flex flex-col gap-2">
      {macros.map((macro) => (
        <li
          key={macro.id}
          className="flex flex-col gap-2 rounded-lg border border-border bg-surface p-3 text-xs"
        >
          <div className="flex items-center justify-between gap-2">
            <div>
              <span className="font-semibold">{macro.name}</span>
              <span className="ml-2 text-text-muted">
                ({macro.stepCount} steps)
              </span>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => onPlay?.(macro.id, varValues[macro.id] ?? {})}
                className="rounded bg-primary px-2.5 py-1 text-white"
              >
                Play
              </button>
              <button
                type="button"
                aria-label={`Delete ${macro.name}`}
                onClick={() => onDelete?.(macro.id)}
                className="rounded border border-red-500/40 px-2.5 py-1 text-red-600"
              >
                Delete
              </button>
            </div>
          </div>

          {macro.variables.length > 0 ? (
            <div className="flex flex-wrap gap-2">
              {macro.variables.map((v) => (
                <label key={v} className="flex items-center gap-1">
                  <span className="text-text-muted">{v}:</span>
                  <input
                    type="text"
                    aria-label={`${macro.name} ${v}`}
                    value={varValues[macro.id]?.[v] ?? ""}
                    onChange={(e) => updateVar(macro.id, v, e.target.value)}
                    className="rounded border border-border bg-bg px-2 py-0.5 text-xs"
                  />
                </label>
              ))}
            </div>
          ) : null}
        </li>
      ))}
    </ul>
  );
}
