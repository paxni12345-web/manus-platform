/**
 * Schedules and webhook triggers management page gated behind the "schedules" flag.
 *
 * Purpose: List recurring schedules, run history, and create webhook triggers using Tabs.
 */

"use client";

import { Plus } from "lucide-react";
import Link from "next/link";

import { RunHistoryTable } from "@/components/schedules/RunHistoryTable";
import { ScheduleList } from "@/components/schedules/ScheduleList";
import { TriggerForm } from "@/components/schedules/TriggerForm";
import { Button } from "@/components/ui/Button";
import { Tabs } from "@/components/ui/Tabs";
import { useFeatureFlag } from "@/hooks/use-feature-flag";
import { useSchedules } from "@/hooks/use-schedules";
import { apiClient } from "@/lib/api-client";
import { useUiStore } from "@/stores/ui-store";

/** Schedules dashboard with Tabs for schedules, run history, and webhook triggers. */
export default function SchedulesPage() {
  const locale = useUiStore((state) => state.locale);
  const isTh = locale === "th";
  const featureEnabled = useFeatureFlag("schedules");

  const {
    schedules,
    triggers,
    isLoading,
    pauseSchedule,
    resumeSchedule,
    runNow,
    deleteSchedule,
  } = useSchedules({ enabled: featureEnabled });

  if (!featureEnabled) {
    return (
      <div className="mx-auto max-w-3xl space-y-4 px-4 py-12 text-center">
        <h1 className="text-xl font-semibold text-text">
          {isTh ? "ฟีเจอร์ตารางเวลายังไม่เปิดใช้งาน" : "Schedules feature is disabled"}
        </h1>
        <Link href="/" className="text-sm text-primary hover:underline">
          {isTh ? "กลับหน้าหลัก" : "Back to home"}
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-6 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-text">
            {isTh ? "ตารางเวลาและทริกเกอร์" : "Schedules & Triggers"}
          </h1>
          <p className="text-sm text-text-muted">
            {isTh
              ? "ตั้งเวลางานอัตโนมัติและจัดการ Webhook"
              : "Automate recurring tasks and webhook triggers."}
          </p>
        </div>
        <Link href="/schedules/new">
          <Button size="sm" leftIcon={<Plus className="h-4 w-4" />}>
            {isTh ? "สร้างตารางเวลา" : "New schedule"}
          </Button>
        </Link>
      </div>

      <Tabs
        defaultValue="schedules"
        label={isTh ? "แท็บตารางเวลา" : "Schedules tabs"}
        items={[
          {
            value: "schedules",
            label: isTh ? "ตารางเวลา" : "Schedules",
            content: (
              <ScheduleList
                schedules={schedules}
                isLoading={isLoading}
                onPause={(id) => void pauseSchedule(id)}
                onResume={(id) => void resumeSchedule(id)}
                onRunNow={(id) => void runNow(id)}
                onDelete={(id) => void deleteSchedule(id)}
                locale={locale}
              />
            ),
          },
          {
            value: "history",
            label: isTh ? "ประวัติการทำงาน" : "Run History",
            content: (
              <RunHistoryTable triggers={triggers} isLoading={isLoading} locale={locale} />
            ),
          },
          {
            value: "webhooks",
            label: isTh ? "Webhook Triggers" : "Webhook Triggers",
            content: (
              <TriggerForm
                onCreateTrigger={(input) =>
                  apiClient.request<{ webhook_url: string; secret: string }>(
                    "/v1/schedules/triggers",
                    { method: "POST", body: input },
                  )
                }
                locale={locale}
              />
            ),
          },
        ]}
      />
    </div>
  );
}
