"use client";

import { useState } from "react";
import { Badge, Button, Switch, Table } from "@agent/ui";

export interface ChannelBridge {
  id: string;
  provider: "slack" | "line" | "telegram" | "discord" | "email";
  workspace: string;
  status: "connected" | "degraded" | "paused";
  enabled: boolean;
  messages_24h: number;
}

const INITIAL_CHANNELS: ChannelBridge[] = [
  { id: "ch_line_1", provider: "line", workspace: "TH-Ops", status: "connected", enabled: true, messages_24h: 1240 },
  { id: "ch_slack_1", provider: "slack", workspace: "Core-Eng", status: "connected", enabled: true, messages_24h: 890 },
  { id: "ch_tg_1", provider: "telegram", workspace: "Alerts", status: "degraded", enabled: true, messages_24h: 45 },
];

export default function AdminChannelsPage() {
  const [channels, setChannels] = useState<ChannelBridge[]>(INITIAL_CHANNELS);
  const [filterProvider, setFilterProvider] = useState<string>("all");

  const toggleChannel = (id: string, next: boolean) => {
    setChannels((prev) =>
      prev.map((c) => (c.id === id ? { ...c, enabled: next, status: next ? "connected" : "paused" } : c)),
    );
  };

  const visible =
    filterProvider === "all" ? channels : channels.filter((c) => c.provider === filterProvider);

  return (
    <div className="space-y-4">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-text">Messaging Channels</h1>
          <p className="text-xs text-text-muted">Monitor LINE, Slack, Telegram, and Discord channel bridges.</p>
        </div>
        <div className="flex gap-2">
          {["all", "line", "slack", "telegram"].map((p) => (
            <Button
              key={p}
              size="sm"
              variant={filterProvider === p ? "primary" : "secondary"}
              onClick={() => setFilterProvider(p)}
            >
              {p}
            </Button>
          ))}
        </div>
      </header>

      <Table
        data={visible.map((c) => ({ ...c }))}
        getRowKey={(row) => row.id}
        columns={[
          { key: "provider", header: "Provider", accessor: (r) => r.provider },
          { key: "workspace", header: "Workspace", accessor: (r) => r.workspace },
          {
            key: "status",
            header: "Status",
            accessor: (r) => (
              <Badge variant={r.status === "connected" ? "success" : r.status === "degraded" ? "warning" : "neutral"} size="sm">
                {r.status}
              </Badge>
            ),
          },
          { key: "msgs", header: "24h Messages", align: "right", accessor: (r) => r.messages_24h },
          {
            key: "enabled",
            header: "Enabled",
            align: "right",
            accessor: (r) => (
              <Switch
                checked={r.enabled}
                onChange={(val) => toggleChannel(r.id, val)}
                aria-label={`Toggle ${r.id}`}
              />
            ),
          },
        ]}
      />
    </div>
  );
}
