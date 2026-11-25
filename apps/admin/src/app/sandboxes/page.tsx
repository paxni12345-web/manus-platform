"use client";

import { useEffect, useState } from "react";
import { Alert } from "@agent/ui";
import { SandboxTable } from "../../components/SandboxTable";
import { adminApi, type AdminSandbox } from "../../lib/admin-api";

export default function AdminSandboxesPage() {
  const [sandboxes, setSandboxes] = useState<AdminSandbox[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    adminApi
      .listSandboxes()
      .then((res) => {
        if (active) setSandboxes(res.items);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load sandboxes");
      });
    return () => {
      active = false;
    };
  }, []);

  const handleTerminate = async (sandboxId: string) => {
    await adminApi.terminateSandbox(sandboxId);
    setSandboxes((prev) =>
      prev.map((s) => (s.id === sandboxId ? { ...s, status: "terminated" } : s)),
    );
  };

  return (
    <div className="space-y-4">
      <header>
        <h1 className="text-xl font-bold text-text">Sandboxes</h1>
        <p className="text-xs text-text-muted">
          Inspect running, pooled, and orphan sandboxes and terminate stuck containers.
        </p>
      </header>

      {error ? <Alert variant="danger">{error}</Alert> : null}

      <SandboxTable sandboxes={sandboxes} onTerminate={handleTerminate} />
    </div>
  );
}
