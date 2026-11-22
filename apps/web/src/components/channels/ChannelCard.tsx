/**
 * Channel card component for connecting, disconnecting, and testing a channel.
 */

"use client";

import { MessageSquare, Plug, PowerOff, Send } from "lucide-react";

import { Button } from "@/components/ui/Button";

export interface ChannelCardProps {
  readonly channel: string;
  readonly label: string;
  readonly connected: boolean;
  readonly webhookActive: boolean;
  readonly onToggleConnect: (channel: string, nextConnected: boolean) => void;
  readonly onTestSend?: (channel: string) => void;
}

/** Status and action card for an external messaging channel. */
export function ChannelCard({
  channel,
  label,
  connected,
  webhookActive,
  onToggleConnect,
  onTestSend,
}: ChannelCardProps) {
  return (
    <section
      aria-label={`${label} channel`}
      className="flex flex-col justify-between gap-4 rounded-lg border border-border bg-surface p-5"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <MessageSquare className="h-5 w-5 text-text-muted" aria-hidden="true" />
          <div>
            <h2 className="text-sm font-semibold text-text">{label}</h2>
            <p className="text-xs text-text-muted">
              {connected ? "Connected" : "Disconnected"} ·{" "}
              {webhookActive ? "Webhook active" : "Webhook paused"}
            </p>
          </div>
        </div>
        <span
          className={`rounded-full px-2 py-0.5 text-xs font-medium ${
            connected
              ? "bg-emerald-500/10 text-emerald-500"
              : "bg-surface-muted text-text-muted"
          }`}
        >
          {connected ? "Enabled" : "Disabled"}
        </span>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <Button
          size="sm"
          variant={connected ? "ghost" : "primary"}
          leftIcon={
            connected ? (
              <PowerOff className="h-3.5 w-3.5" />
            ) : (
              <Plug className="h-3.5 w-3.5" />
            )
          }
          onClick={() => onToggleConnect(channel, !connected)}
        >
          {connected ? "Disconnect" : "Connect"}
        </Button>

        {connected && onTestSend && (
          <Button
            size="sm"
            variant="ghost"
            leftIcon={<Send className="h-3.5 w-3.5" />}
            onClick={() => onTestSend(channel)}
          >
            Test
          </Button>
        )}
      </div>
    </section>
  );
}
