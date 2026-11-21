/**
 * Header notification bell button with unread badge and interactive popover feed.
 *
 * Purpose: Display unread count from useNotificationStore (or props) and decrement on read.
 */

"use client";

import { Bell, CheckCheck } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { useNotificationStore, type NotificationItem } from "@/stores/notification-store";

export interface NotificationBellProps {
  readonly items?: readonly NotificationItem[];
  readonly unreadCount?: number;
  readonly onMarkRead?: (id: string) => void | Promise<void>;
  readonly onMarkAllRead?: () => void | Promise<void>;
}

/** Notification bell with unread counter badge and dropdown quick-read popover. */
export function NotificationBell({
  items: itemsProp,
  unreadCount: unreadProp,
  onMarkRead,
  onMarkAllRead,
}: NotificationBellProps = {}) {
  const [open, setOpen] = useState(false);

  const storeItems = useNotificationStore((s) => s.items);
  const storeUnread = useNotificationStore((s) => s.unreadCount);
  const storeMarkRead = useNotificationStore((s) => s.markRead);
  const storeMarkAllRead = useNotificationStore((s) => s.markAllRead);

  const items = itemsProp ?? storeItems;
  const unreadCount = unreadProp ?? storeUnread;
  const handleMarkRead = onMarkRead ?? storeMarkRead;
  const handleMarkAllRead = onMarkAllRead ?? storeMarkAllRead;

  return (
    <div className="relative inline-block">
      <Button
        variant="ghost"
        size="icon"
        aria-label={`Notifications (${unreadCount} unread)`}
        aria-expanded={open}
        onClick={() => setOpen((prev) => !prev)}
      >
        <Bell className="h-5 w-5" />
        {unreadCount > 0 && (
          <span
            data-testid="notification-unread-badge"
            className="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-danger px-1 text-[10px] font-semibold text-white"
          >
            {unreadCount > 99 ? "99+" : unreadCount}
          </span>
        )}
      </Button>

      {open && (
        <div
          role="region"
          aria-label="Recent notifications"
          className="absolute right-0 z-40 mt-2 w-80 rounded-lg border border-border bg-surface shadow-lg"
        >
          <div className="flex items-center justify-between border-b border-border px-3 py-2">
            <span className="text-sm font-semibold text-text">Notifications</span>
            {unreadCount > 0 && (
              <Button
                variant="ghost"
                size="sm"
                leftIcon={<CheckCheck className="h-3.5 w-3.5" />}
                onClick={() => void handleMarkAllRead()}
              >
                Mark all read
              </Button>
            )}
          </div>

          <div className="max-h-72 overflow-y-auto divide-y divide-border">
            {items.length === 0 ? (
              <p className="p-4 text-center text-xs text-text-muted">No notifications yet.</p>
            ) : (
              items.slice(0, 8).map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => {
                    if (!item.read) {
                      void handleMarkRead(item.id);
                    }
                  }}
                  className="flex w-full items-start gap-2.5 px-3 py-2.5 text-left transition-colors hover:bg-surface-elevated"
                >
                  <span
                    aria-hidden="true"
                    className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${
                      item.read ? "bg-transparent" : "bg-primary"
                    }`}
                  />
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-xs font-medium text-text">{item.title}</div>
                    <div className="line-clamp-2 text-xs text-text-muted">{item.body}</div>
                  </div>
                </button>
              ))
            )}
          </div>

          <div className="border-t border-border px-3 py-2 text-center">
            <Link
              href="/notifications"
              onClick={() => setOpen(false)}
              className="text-xs font-medium text-primary hover:underline"
            >
              View all notifications
            </Link>
          </div>
        </div>
      )}
    </div>
  );
}
