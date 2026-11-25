import type { Locale, TaskStatus } from "@agent/contracts";
import { StyleSheet, Text, View } from "react-native";

export interface TaskStatusPillProps {
  readonly status: TaskStatus;
  readonly locale?: Locale;
}

const STATUS_META: Readonly<
  Record<TaskStatus, { bg: string; fg: string; th: string; en: string }>
> = {
  queued: { bg: "#EEF2F6", fg: "#475569", th: "รอคิว", en: "Queued" },
  running: { bg: "#DBEAFE", fg: "#1D4ED8", th: "กำลังทำงาน", en: "Running" },
  waiting_user: { bg: "#FEF3C7", fg: "#B45309", th: "รอการตอบกลับ", en: "Needs Input" },
  done: { bg: "#DCFCE7", fg: "#15803D", th: "เสร็จสิ้น", en: "Done" },
  failed: { bg: "#FEE2E2", fg: "#B91C1C", th: "ล้มเหลว", en: "Failed" },
  cancelled: { bg: "#F1F5F9", fg: "#64748B", th: "ยกเลิกแล้ว", en: "Cancelled" },
};

export function getTaskStatusLabel(status: TaskStatus, locale: Locale = "th"): string {
  const meta = STATUS_META[status];
  return locale === "th" ? meta.th : meta.en;
}

export function TaskStatusPill({ status, locale = "th" }: TaskStatusPillProps) {
  const meta = STATUS_META[status];
  const label = locale === "th" ? meta.th : meta.en;

  return (
    <View
      testID={`status-pill-${status}`}
      accessibilityRole="text"
      accessibilityLabel={label}
      style={[styles.pill, { backgroundColor: meta.bg }]}
    >
      <Text style={[styles.label, { color: meta.fg }]}>{label}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  pill: {
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 999,
    alignSelf: "flex-start",
  },
  label: {
    fontSize: 12,
    fontWeight: "600",
  },
});
