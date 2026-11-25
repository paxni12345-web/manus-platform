"use client";

import { useEffect, useState } from "react";
import { Alert } from "@agent/ui";
import { FlagEditor } from "../../components/FlagEditor";
import { adminApi, type FeatureFlag } from "../../lib/admin-api";

export default function AdminFlagsPage() {
  const [flags, setFlags] = useState<FeatureFlag[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [savedKey, setSavedKey] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    adminApi
      .listFlags()
      .then((res) => {
        if (active) setFlags(res.items);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load feature flags");
      });
    return () => {
      active = false;
    };
  }, []);

  const handleSave = async (updated: FeatureFlag) => {
    const res = await adminApi.updateFlag(updated);
    setFlags((prev) => prev.map((f) => (f.key === res.key ? res : f)));
    setSavedKey(res.key);
  };

  return (
    <div className="space-y-4">
      <header>
        <h1 className="text-xl font-bold text-text">Feature Flags</h1>
        <p className="text-xs text-text-muted">
          Manage gradual rollouts and targeting rules. Every update is audited.
        </p>
      </header>

      {error ? <Alert variant="danger">{error}</Alert> : null}
      {savedKey ? <Alert variant="success">Updated flag {savedKey} and recorded audit entry.</Alert> : null}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {flags.map((flag) => (
          <FlagEditor key={flag.key} flag={flag} onSave={handleSave} />
        ))}
      </div>
    </div>
  );
}
