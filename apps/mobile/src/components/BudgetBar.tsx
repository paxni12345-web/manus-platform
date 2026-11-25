import type { Locale, Money } from "@agent/contracts";
import { StyleSheet, Text, View } from "react-native";

import { formatMoney } from "@/lib/format";

export interface BudgetBarProps {
  readonly usedUsd: Money | number;
  readonly limitUsd: Money | number;
  readonly locale?: Locale;
}

export function BudgetBar({ usedUsd, limitUsd, locale = "th" }: BudgetBarProps) {
  const used = typeof usedUsd === "number" ? usedUsd : Number.parseFloat(usedUsd) || 0;
  const limit = typeof limitUsd === "number" ? limitUsd : Number.parseFloat(limitUsd) || 1;
  const pct = Math.min(100, Math.max(0, (used / Math.max(limit, 0.0001)) * 100));
  const fillColor = pct >= 95 ? "#DC2626" : pct >= 80 ? "#D97706" : "#1D4ED8";

  return (
    <View testID="budget-bar" style={styles.container}>
      <View style={styles.row}>
        <Text style={styles.label}>{locale === "th" ? "งบประมาณที่ใช้" : "Budget Used"}</Text>
        <Text style={styles.amount}>
          {formatMoney(used, locale)} / {formatMoney(limit, locale)}
        </Text>
      </View>
      <View style={styles.track}>
        <View style={[styles.fill, { width: `${pct}%`, backgroundColor: fillColor }]} />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { gap: 6 },
  row: { flexDirection: "row", justifyContent: "space-between" },
  label: { fontSize: 13, fontWeight: "600", color: "#334155" },
  amount: { fontSize: 13, fontWeight: "600", color: "#0F172A" },
  track: {
    height: 8,
    borderRadius: 999,
    backgroundColor: "#E2E8F0",
    overflow: "hidden",
  },
  fill: {
    height: "100%",
    borderRadius: 999,
  },
});
