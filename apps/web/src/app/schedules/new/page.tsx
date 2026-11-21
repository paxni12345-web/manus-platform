/**
 * Create new schedule page gated behind the default-OFF "schedules" feature flag.
 *
 * Purpose: Render ScheduleForm with CronBuilder and redirect to /schedules on creation.
 */

"use client";

import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { ScheduleForm } from "@/components/schedules/ScheduleForm";
import { useFeatureFlag } from "@/hooks/use-feature-flag";
import { useSchedules } from "@/hooks/use-schedules";
import { useUiStore } from "@/stores/ui-store";

/** Page for creating a new recurring cron schedule. */
export default function NewSchedulePage() {
  const router = useRouter();
  const locale = useUiStore((state) => state.locale);
  const isTh = locale === "th";
  const featureEnabled = useFeatureFlag("schedules");

  const { createSchedule } = useSchedules({ enabled: featureEnabled });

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
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-6 sm:px-6">
      <div className="space-y-1">
        <Link
          href="/schedules"
          className="inline-flex items-center gap-1 text-xs text-text-muted hover:text-text"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          {isTh ? "กลับไปยังตารางเวลา" : "Back to schedules"}
        </Link>
        <h1 className="text-2xl font-semibold text-text">
          {isTh ? "สร้างตารางเวลาใหม่" : "Create Schedule"}
        </h1>
      </div>

      <div className="rounded-xl border border-border bg-surface p-6">
        <ScheduleForm
          onSubmit={async (input) => {
            await createSchedule(input);
            router.push("/schedules");
          }}
          onCancel={() => router.push("/schedules")}
          locale={locale}
        />
      </div>
    </div>
  );
}
