/**
 * Channels settings page for connecting LINE OA, Telegram, Discord, and Web Widget.
 */

"use client";

import { useState } from "react";

import { ChannelCard } from "@/components/channels/ChannelCard";
import { LinkCodeDialog } from "@/components/channels/LinkCodeDialog";
import { WidgetEmbedCode } from "@/components/channels/WidgetEmbedCode";

interface ChannelItem {
  readonly id: string;
  readonly label: string;
  readonly connected: boolean;
}

const INITIAL_CHANNELS: readonly ChannelItem[] = [
  { id: "line_oa", label: "LINE Official Account", connected: false },
  { id: "telegram", label: "Telegram Bot", connected: false },
  { id: "discord", label: "Discord", connected: false },
  { id: "web_widget", label: "Web Chat Widget", connected: true },
];

/** Settings page for managing external messaging channels. */
export default function ChannelsSettingsPage() {
  const [channels, setChannels] = useState<readonly ChannelItem[]>(INITIAL_CHANNELS);
  const [allowedDomains, setAllowedDomains] = useState<readonly string[]>(["app.manus.local"]);
  const [linkDialogOpen, setLinkDialogOpen] = useState(false);

  const handleToggle = (channelId: string, nextConnected: boolean) => {
    setChannels((prev) =>
      prev.map((ch) => (ch.id === channelId ? { ...ch, connected: nextConnected } : ch)),
    );
  };

  return (
    <main className="mx-auto max-w-4xl space-y-6 px-4 py-8">
      <div>
        <h1 className="text-2xl font-semibold text-text">Channels</h1>
        <p className="text-sm text-text-muted">
          Connect external messaging channels and manage embeddable web chat widgets.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        {channels.map((ch) => (
          <ChannelCard
            key={ch.id}
            channel={ch.id}
            label={ch.label}
            connected={ch.connected}
            webhookActive={ch.connected}
            onToggleConnect={handleToggle}
            onTestSend={() => setLinkDialogOpen(true)}
          />
        ))}
      </div>

      <LinkCodeDialog
        open={linkDialogOpen}
        channelLabel="LINE Official Account"
        code="A1B2C3D4"
        remainingSeconds={180}
        onRegenerate={() => {}}
        onClose={() => setLinkDialogOpen(false)}
      />

      <WidgetEmbedCode
        widgetId="wgt_default"
        allowedDomains={allowedDomains}
        onAddDomain={(d) => setAllowedDomains((prev) => [...prev, d])}
      />
    </main>
  );
}
