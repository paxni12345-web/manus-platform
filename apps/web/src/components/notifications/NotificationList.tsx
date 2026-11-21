/**
 * Full notification feed list with All/Unread tabs and mark-read actions.
 *
 * Purpose: Render paginated/filtered notifications with accessible mark-read controls.
 */

"use client";

import { Check, CheckCheck } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/Tabs";
import type { NotificationItem } from "@/stores/notification-store";

export interface NotificationListProps {
  readonly items: readonly NotificationItem[];
  readonly loading?: boolean;
  readonly onMarkRead?: (id: string) => void | Promise<void>;
  readonly onMarkAllRead?: () => void | Promise<void>;
}

/** Notification feed list with All/Unread filter tabs and mark-read controls. */
export function NotificationList({
  items,
  loading = false,
  onMarkRead,
  onMarkAllRead,
}: NotificationListProps) {
  const [filter, setFilter] = useState<"all" | "unread">("all");
  const unreadCount = items.filter((i) => !i.read).length;
  const visible = filter === "unread" ? items.filter((i) => !i.read) : items;

  if (loading) {
    return (
      <div
        aria-busy="true"
        className="rounded-lg border border-border bg-surface p-6 text-sm text-text-muted"
      >
        Loading notifications...
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Tabs
          value={filter}
          onValueChange={(val) => setFilter(val as "all" | "unread")}
          label="Notification filter"
        >
          <TabsList>
            <TabsTrigger value="all">All ({items.length})</TabsTrigger>
            <TabsTrigger value="unread">Unread ({unreadCount})</TabsTrigger>
          </TabsList>
        </Tabs>

        {unreadCount > 0 && onMarkAllRead && (
          <Button
            variant="outline"
            size="sm"
            leftIcon={<CheckCheck className="h-4 w-4" />}
            onClick={() => void onMarkAllRead()}
          >
            Mark all read
          </Button>
        )}
      </div>

      {visible.length === 0 ? (
        <div className="rounded-lg border border-border bg-surface p-8 text-center text-sm text-text-muted">
          {filter === "unread" ? "You have no unread notifications." : "No notifications yet."}
        </div>
      ) : (
        <ul className="divide-y divide-border rounded-lg border border-border bg-surface">
          {visible.map((item) => (
            <li
              key={item.id}
              className={`flex items-start justify-between gap-4 p-4 ${
                item.read ? "opacity-75" : "bg-primary/5"
              }`}
            >
              <div className="min-w-0 flex-1 space-y-1">
                <div className="flex items-center gap-2">
                  {!item.read && (
                    <span
                      aria-label="Unread"
                      className="h-2 w-2 shrink-0 rounded-full bg-primary"
                    />
                  )}
                  <span className="text-sm font-medium text-text">{item.title}</span>
                  <span className="text-xs text-text-muted">
                    {new Date(item.created_at).toLocaleString()}
                  </span>
                </div>
                <p className="text-sm text-text-muted">{item.body}</p>
                {item.action_url && (
                  <Link
                    href={item.action_url}
                    className="inline-block text-xs font-medium text-primary hover:underline"
                  >
                    Open details
                  </Link>
                )}
              </div>

              {!item.read && onMarkRead && (
                <Button
                  variant="ghost"
                  size="sm"
                  leftIcon={<Check className="h-3.5 w-3.5" />}
                  onClick={() => void onMarkRead(item.id)}
                >
                  Mark read
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
