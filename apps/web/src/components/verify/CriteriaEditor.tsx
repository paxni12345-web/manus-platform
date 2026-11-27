/**
 * CriteriaEditor allows users to edit, add, and remove acceptance criteria before/after runs.
 *
 * Purpose: Mark user-authored/edited criteria with `edited_by: "user"` and `locked: true`.
 * Constraints: Zero `any`, accessible labels/roles, <= 200 LOC.
 */

"use client";

import React, { useState } from "react";

export interface CriteriaItem {
  id: string;
  text: string;
  checker: string;
  required: boolean;
  weight?: number;
  edited_by: "agent" | "user";
  locked: boolean;
}

export interface CriteriaEditorProps {
  items: CriteriaItem[];
  onChange: (items: CriteriaItem[]) => void;
  onSave?: (items: CriteriaItem[]) => void;
  readOnly?: boolean;
}

export function CriteriaEditor({
  items,
  onChange,
  onSave,
  readOnly = false,
}: CriteriaEditorProps): React.ReactElement {
  const [newText, setNewText] = useState("");
  const [newChecker, setNewChecker] = useState("llm_judge");

  const handleAdd = (e: React.FormEvent): void => {
    e.preventDefault();
    const trimmed = newText.trim();
    if (!trimmed || readOnly) return;
    const nextItem: CriteriaItem = {
      id: `user-${Date.now()}-${items.length + 1}`,
      text: trimmed,
      checker: newChecker,
      required: true,
      edited_by: "user",
      locked: true,
    };
    onChange([...items, nextItem]);
    setNewText("");
  };

  const handleTextChange = (id: string, text: string): void => {
    if (readOnly) return;
    onChange(
      items.map((item) =>
        item.id === id
          ? { ...item, text, edited_by: "user", locked: true }
          : item
      )
    );
  };

  const handleRemove = (id: string): void => {
    if (readOnly) return;
    onChange(items.filter((item) => item.id !== id));
  };

  return (
    <section aria-label="Acceptance criteria editor" className="space-y-3">
      <ul className="space-y-2" aria-label="Acceptance criteria">
        {items.map((item, idx) => (
          <li
            key={item.id}
            className="flex items-center gap-2 rounded-md border border-border bg-card p-2"
          >
            <input
              type="text"
              aria-label={`Criterion ${idx + 1} text`}
              value={item.text}
              disabled={readOnly}
              onChange={(e) => handleTextChange(item.id, e.target.value)}
              className="flex-1 rounded border border-input bg-background px-2 py-1 text-sm"
            />
            <span className="text-xs text-muted-foreground">{item.checker}</span>
            {item.locked ? (
              <span
                className="rounded bg-muted px-1.5 py-0.5 text-[11px]"
                aria-label="Locked criterion"
              >
                Locked
              </span>
            ) : null}
            {!readOnly ? (
              <button
                type="button"
                aria-label={`Remove criterion ${item.text}`}
                onClick={() => handleRemove(item.id)}
                className="rounded px-2 py-1 text-xs text-destructive hover:bg-destructive/10"
              >
                Remove
              </button>
            ) : null}
          </li>
        ))}
      </ul>

      {!readOnly ? (
        <form onSubmit={handleAdd} className="flex items-center gap-2">
          <input
            type="text"
            aria-label="New criterion text"
            placeholder="Add acceptance criterion..."
            value={newText}
            onChange={(e) => setNewText(e.target.value)}
            className="flex-1 rounded border border-input bg-background px-2 py-1 text-sm"
          />
          <select
            aria-label="New criterion checker"
            value={newChecker}
            onChange={(e) => setNewChecker(e.target.value)}
            className="rounded border border-input bg-background px-2 py-1 text-sm"
          >
            <option value="llm_judge">llm_judge</option>
            <option value="file_exists">file_exists</option>
            <option value="schema_valid">schema_valid</option>
            <option value="test_pass">test_pass</option>
          </select>
          <button
            type="submit"
            className="rounded bg-primary px-3 py-1 text-sm font-medium text-primary-foreground"
          >
            Add criterion
          </button>
        </form>
      ) : null}

      {onSave && !readOnly ? (
        <div className="flex justify-end">
          <button
            type="button"
            onClick={() => onSave(items)}
            className="rounded bg-primary px-3 py-1.5 text-sm font-medium text-primary-foreground"
          >
            Save criteria
          </button>
        </div>
      ) : null}
    </section>
  );
}
