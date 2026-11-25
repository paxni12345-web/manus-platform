"use client";

import { useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { Alert, Button, Switch } from "@agent/ui";
import type { FeatureFlag } from "../lib/admin-api";

export interface FlagEditorProps {
  flag: FeatureFlag;
  onSave: (updated: FeatureFlag) => Promise<void> | void;
}

export function FlagEditor({ flag, onSave }: FlagEditorProps) {
  const [enabled, setEnabled] = useState(flag.enabled);
  const [rollout, setRollout] = useState(String(flag.rollout_percent));
  const [rules, setRules] = useState(flag.rules);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const validate = (): number | null => {
    const num = Number(rollout);
    if (rollout.trim() === "" || Number.isNaN(num) || !Number.isInteger(num) || num < 0 || num > 100) {
      setError("Rollout percentage must be an integer between 0 and 100.");
      return null;
    }
    for (const rule of rules) {
      if (!rule.attribute.trim() || !rule.value.trim()) {
        setError("Every targeting rule must have an attribute and value.");
        return null;
      }
    }
    setError(null);
    return num;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const validRollout = validate();
    if (validRollout === null) return;
    setSaving(true);
    try {
      await onSave({
        ...flag,
        enabled,
        rollout_percent: validRollout,
        rules,
        updated_at: new Date().toISOString(),
      });
    } finally {
      setSaving(false);
    }
  };

  return (
    <form
      onSubmit={(e) => void handleSubmit(e)}
      className="space-y-3 rounded-lg border border-border bg-surface-elevated p-4 shadow-panel"
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="font-mono text-sm font-semibold text-text">{flag.key}</h3>
          <p className="text-xs text-text-muted">{flag.description}</p>
        </div>
        <Switch checked={enabled} onChange={setEnabled} aria-label={`Toggle ${flag.key}`} />
      </div>

      <div className="flex items-center gap-3">
        <label className="text-xs font-medium text-text" htmlFor={`rollout-${flag.key}`}>
          Rollout %
        </label>
        <input
          id={`rollout-${flag.key}`}
          type="number"
          value={rollout}
          onChange={(e) => setRollout(e.target.value)}
          className="h-9 w-24 rounded-md border border-border bg-surface px-2.5 text-sm text-text"
        />
      </div>

      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <span className="text-xs font-medium text-text-muted">Targeting Rules</span>
          <Button
            type="button"
            size="sm"
            variant="ghost"
            icon={<Plus className="h-3.5 w-3.5" />}
            onClick={() => setRules([...rules, { attribute: "plan", operator: "eq", value: "pro" }])}
          >
            Add Rule
          </Button>
        </div>
        {rules.map((rule, idx) => (
          <div key={idx} className="flex items-center gap-2">
            <input
              aria-label={`Rule ${idx + 1} attribute`}
              value={rule.attribute}
              onChange={(e) => {
                const next = [...rules];
                next[idx] = { ...rule, attribute: e.target.value };
                setRules(next);
              }}
              placeholder="attribute"
              className="h-8 flex-1 rounded border border-border bg-surface px-2 text-xs text-text"
            />
            <input
              aria-label={`Rule ${idx + 1} value`}
              value={rule.value}
              onChange={(e) => {
                const next = [...rules];
                next[idx] = { ...rule, value: e.target.value };
                setRules(next);
              }}
              placeholder="value"
              className="h-8 flex-1 rounded border border-border bg-surface px-2 text-xs text-text"
            />
            <Button
              type="button"
              size="sm"
              variant="ghost"
              aria-label={`Remove rule ${idx + 1}`}
              onClick={() => setRules(rules.filter((_, i) => i !== idx))}
            >
              <Trash2 className="h-3.5 w-3.5 text-danger" />
            </Button>
          </div>
        ))}
      </div>

      {error ? <Alert variant="danger">{error}</Alert> : null}

      <div className="flex justify-end">
        <Button type="submit" size="sm" loading={saving}>
          Save Flag
        </Button>
      </div>
    </form>
  );
}
