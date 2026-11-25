import type { Locale, TaskSummary } from "@agent/contracts";
import { Pressable, StyleSheet, Text, View } from "react-native";

import { formatMoney, formatRelativeTime } from "@/lib/format";
import { TaskStatusPill } from "./TaskStatusPill";

export interface TaskCardProps {
  readonly task: TaskSummary;
  readonly locale?: Locale;
  readonly onPress?: (taskId: string) => void;
}

export function TaskCard({ task, locale = "th", onPress }: TaskCardProps) {
  const modeLabel = task.mode === "deep" ? (locale === "th" ? "โหมดลึก" : "Deep") : locale === "th" ? "โหมดเร็ว" : "Fast";

  return (
    <Pressable
      testID={`task-card-${task.id}`}
      accessibilityRole="button"
      onPress={() => onPress?.(task.id)}
      style={({ pressed }) => [styles.card, pressed && styles.pressed]}
    >
      <View style={styles.header}>
        <Text numberOfLines={2} style={styles.title}>
          {task.title || task.id}
        </Text>
        <TaskStatusPill status={task.status} locale={locale} />
      </View>

      <View style={styles.meta}>
        <Text style={styles.metaText}>{modeLabel}</Text>
        <Text style={styles.metaText}>{formatMoney(task.spent_usd, locale)}</Text>
        <Text style={styles.metaText}>{formatRelativeTime(task.created_at, locale)}</Text>
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: "#FFFFFF",
    borderRadius: 12,
    padding: 14,
    borderWidth: 1,
    borderColor: "#E2E8F0",
    gap: 10,
  },
  pressed: {
    opacity: 0.85,
  },
  header: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "flex-start",
    gap: 10,
  },
  title: {
    flex: 1,
    fontSize: 15,
    fontWeight: "600",
    color: "#0F172A",
  },
  meta: {
    flexDirection: "row",
    justifyContent: "space-between",
  },
  metaText: {
    fontSize: 12,
    color: "#64748B",
  },
});
