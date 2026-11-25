import type { Locale, Plan, TodoStatus } from "@agent/contracts";
import { StyleSheet, Text, View } from "react-native";

export interface PlanChecklistProps {
  readonly plan: Plan;
  readonly locale?: Locale;
}

const ICON_MAP: Readonly<Record<TodoStatus, string>> = {
  done: "✓",
  in_progress: "●",
  pending: "○",
  blocked: "!",
};

export function PlanChecklist({ plan, locale = "th" }: PlanChecklistProps) {
  if (plan.items.length === 0) return null;

  const title = locale === "th" ? "แผนการทำงาน" : "Execution Plan";

  return (
    <View testID="plan-checklist" style={styles.container}>
      <Text style={styles.title}>{title}</Text>
      {plan.items.map((item) => (
        <View key={item.id} testID={`plan-item-${item.id}`} style={styles.row}>
          <Text
            style={[
              styles.icon,
              item.status === "done"
                ? styles.done
                : item.status === "in_progress"
                  ? styles.inProgress
                  : item.status === "blocked"
                    ? styles.blocked
                    : styles.pending,
            ]}
          >
            {ICON_MAP[item.status]}
          </Text>
          <Text
            style={[
              styles.itemText,
              item.status === "done" && styles.itemDoneText,
            ]}
          >
            {item.text}
          </Text>
        </View>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    backgroundColor: "#FFFFFF",
    borderRadius: 12,
    borderWidth: 1,
    borderColor: "#E2E8F0",
    padding: 12,
    gap: 8,
  },
  title: {
    fontSize: 13,
    fontWeight: "700",
    color: "#0F172A",
  },
  row: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: 8,
  },
  icon: {
    width: 16,
    textAlign: "center",
    fontSize: 13,
    fontWeight: "700",
  },
  done: { color: "#15803D" },
  inProgress: { color: "#1D4ED8" },
  blocked: { color: "#B91C1C" },
  pending: { color: "#94A3B8" },
  itemText: {
    flex: 1,
    fontSize: 13,
    color: "#334155",
  },
  itemDoneText: {
    color: "#64748B",
    textDecorationLine: "line-through",
  },
});
