"use client";

import { useEffect, useState } from "react";
import { Alert } from "@agent/ui";
import { ModerationItem } from "../../components/ModerationItem";
import { adminApi, type ModerationCase } from "../../lib/admin-api";

export default function AdminModerationPage() {
  const [cases, setCases] = useState<ModerationCase[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    adminApi
      .listModeration()
      .then((res) => {
        if (active) setCases(res.items);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load moderation queue");
      });
    return () => {
      active = false;
    };
  }, []);

  const handleDecide = async (
    caseId: string,
    decision: "approved" | "rejected",
    reason: string,
  ) => {
    const res = await adminApi.decideModeration(caseId, decision, reason);
    setCases((prev) => prev.map((c) => (c.id === caseId ? { ...c, status: decision } : c)));
    return res;
  };

  return (
    <div className="space-y-4">
      <header>
        <h1 className="text-xl font-bold text-text">Content Moderation Queue</h1>
        <p className="text-xs text-text-muted">
          Review flagged tasks and record audited approve/reject decisions.
        </p>
      </header>

      {error ? <Alert variant="danger">{error}</Alert> : null}

      <div className="space-y-4">
        {cases.map((item) => (
          <ModerationItem key={item.id} item={item} onDecide={handleDecide} />
        ))}
      </div>
    </div>
  );
}
