/**
 * Notifications center page with feed and preference matrix tabs, gated by `notifications` flag.
 */

"use client";

import { useState } from "react";

import { ErrorBoundaryCard } from "@/components/common/ErrorBoundaryCard";
import { NotFoundState } from "@/components/common/NotFoundState";
import { NotificationList } from "@/components/notifications/NotificationList";
import { PreferenceMatrix } from "@/components/notifications/PreferenceMatrix";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/Tabs";
import { useFeatureFlag } from "@/hooks/use-feature-flag";
import { useNotifications } from "@/hooks/use-notifications";

/** Notifications feed and delivery preferences page. */
export default function NotificationsPage() {
  const enabled = useFeatureFlag("notifications");
  const [tab, setTab] = useState("feed");
  const {
    items,
    preferences,
    isLoading,
    error,
    markRead,
    markAllRead,
    updatePreferences,
    refetch,
  } = useNotifications({ enabled });

  if (!enabled) {
    return (
      <main className="mx-auto max-w-4xl px-4 py-10">
        <NotFoundState
          title="Notifications unavailable"
          description="The notifications center is currently disabled."
        />
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-4xl space-y-6 px-4 py-8">
      <div>
        <h1 className="text-2xl font-semibold text-text">Notifications</h1>
        <p className="text-sm text-text-muted">
          Review recent activity alerts and configure delivery preferences.
        </p>
      </div>

      {error && <ErrorBoundaryCard error={error} onRetry={() => void refetch()} />}

      <Tabs value={tab} onValueChange={setTab} label="Notifications sections">
        <TabsList>
          <TabsTrigger value="feed">Feed</TabsTrigger>
          <TabsTrigger value="preferences">Preferences</TabsTrigger>
        </TabsList>
        <TabsContent value="feed" className="pt-4">
          <NotificationList
            items={items}
            loading={isLoading}
            onMarkRead={markRead}
            onMarkAllRead={markAllRead}
          />
        </TabsContent>
        <TabsContent value="preferences" className="pt-4">
          <PreferenceMatrix
            preferences={preferences}
            loading={isLoading}
            onUpdate={updatePreferences}
          />
        </TabsContent>
      </Tabs>
    </main>
  );
}
