/**
 * Schedule detail and edit page gated behind the default-OFF "schedules" feature flag.
 *
 * Purpose: Inspect, edit, pause/resume, run-now, delete, and view trigger history for one schedule.
 */

"use client";

import { ArrowLeft, Pause, Play, Trash2, Zap } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";

import { RunHistoryTable } from "@/components/schedules/RunHistoryTable";
import { ScheduleForm } from "@/components/schedules/ScheduleForm";
import { Button } from "@/components/ui/Button";
import { useFeatureFlag } from "@/hooks/use-feature-flag";
import { useSchedules } from "@/hooks/use-schedules";
import { useUiStore } from "@/stores/ui-store";

/** Detail view for editing a single schedule and reviewing its trigger runs. */
export default function ScheduleDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const locale = useUiStore((state) => state.locale);
  const isTh = locale === "th";
  const featureEnabled = useFeatureFlag("schedules");

  const scheduleId = params?.id ?? "";
  const {
    schedules,
    triggers,
    isLoading,
    updateSchedule,
    deleteSchedule,
    pauseSchedule,
    resumeSchedule,
    runNow,
  } = useSchedules({ scheduleId, enabled: featureEnabled && Boolean(scheduleId) });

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

  const schedule = schedules.find((s) => s.id === scheduleId) ?? null;

  return (
    <div className="mx-auto max-w-4xl space-y-6 px-4 py-6 sm:px-6">
      <Link
        href="/schedules"
        className="inline-flex items-center gap-1 text-xs text-text-muted hover:text-text"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        {isTh ? "กลับไปยังตารางเวลา" : "Back to schedules"}
      </Link>

      {isLoading || !schedule ? (
        <div className="h-48 animate-pulse rounded-xl border border-border bg-surface-elevated" />
      ) : (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h1 className="text-2xl font-semibold text-text">{schedule.name}</h1>
            <div className="flex flex-wrap items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => void runNow(schedule.id)}
                leftIcon={<Zap className="h-3.5 w-3.5" />}
              >
                {isTh ? "รันทันที" : "Run now"}
              </Button>
              {schedule.status === "active" ? (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => void pauseSchedule(schedule.id)}
                  leftIcon={<Pause className="h-3.5 w-3.5" />}
                >
                  {isTh ? "หยุดชั่วคราว" : "Pause"}
                </Button>
              ) : (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => void resumeSchedule(schedule.id)}
                  leftIcon={<Play className="h-3.5 w-3.5" />}
                >
                  {isTh ? "ทำงานต่อ" : "Resume"}
                </Button>
              )}
              <Button
                variant="danger"
                size="sm"
                onClick={async () => {
                  await deleteSchedule(schedule.id);
                  router.push("/schedules");
                }}
                leftIcon={<Trash2 className="h-3.5 w-3.5" />}
              >
                {isTh ? "ลบ" : "Delete"}
              </Button>
            </div>
          </div>

          <div className="rounded-xl border border-border bg-surface p-6">
            <ScheduleForm
              initialValues={schedule}
              onSubmit={async (input) => {
                await updateSchedule(schedule.id, input);
              }}
              submitLabel={isTh ? "อัปเดตตารางเวลา" : "Update schedule"}
              locale={locale}
            />
          </div>

          <div className="space-y-3">
            <h2 className="text-lg font-semibold text-text">
              {isTh ? "ประวัติการทำงาน" : "Run History"}
            </h2>
            <RunHistoryTable triggers={triggers} locale={locale} />
          </div>
        </>
      )}
    </div>
  );
}
