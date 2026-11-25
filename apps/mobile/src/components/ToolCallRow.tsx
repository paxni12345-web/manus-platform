import type { Locale } from "@agent/contracts";
import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";

import type { ToolCallEntry } from "@/lib/event-reducer";

export interface ToolCallRowProps {
  readonly entry: ToolCallEntry;
  readonly locale?: Locale;
}

export function ToolCallRow({ entry, locale = "th" }: ToolCallRowProps) {
  const [expanded, setExpanded] = useState(false);

  const statusLabel =
    entry.status === "running"
      ? locale === "th"
        ? "กำลังรัน"
        : "Running"
      : entry.status === "ok"
        ? locale === "th"
          ? "สำเร็จ"
          : "OK"
        : locale === "th"
          ? "ผิดพลาด"
          : "Error";

  return (
    <View testID={`tool-call-${entry.stepId}`} style={styles.container}>
      <Pressable
        accessibilityRole="button"
        onPress={() => setExpanded((prev) => !prev)}
        style={styles.header}
      >
        <Text style={styles.toolName} numberOfLines={1}>
          {entry.tool}
        </Text>
        <Text
          style={[
            styles.status,
            entry.status === "error"
              ? styles.statusError
              : entry.status === "ok"
                ? styles.statusOk
                : styles.statusRunning,
          ]}
        >
          {statusLabel} {expanded ? "▲" : "▼"}
        </Text>
      </Pressable>

      {expanded && (
        <View style={styles.body}>
          <Text style={styles.sectionLabel}>Args</Text>
          <Text style={styles.mono}>{JSON.stringify(entry.argsPreview, null, 2)}</Text>
          {entry.outputPreview ? (
            <>
              <Text style={styles.sectionLabel}>Output</Text>
              <Text style={styles.mono}>{entry.outputPreview}</Text>
            </>
          ) : null}
          {entry.error ? (
            <Text style={styles.errorText}>{entry.error.message}</Text>
          ) : null}
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    borderRadius: 10,
    borderWidth: 1,
    borderColor: "#E2E8F0",
    backgroundColor: "#FFFFFF",
    marginVertical: 4,
    overflow: "hidden",
  },
  header: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    paddingHorizontal: 12,
    paddingVertical: 10,
  },
  toolName: {
    flex: 1,
    fontSize: 13,
    fontWeight: "600",
    color: "#1E293B",
  },
  status: {
    fontSize: 12,
    fontWeight: "600",
  },
  statusRunning: { color: "#1D4ED8" },
  statusOk: { color: "#15803D" },
  statusError: { color: "#B91C1C" },
  body: {
    borderTopWidth: 1,
    borderTopColor: "#F1F5F9",
    padding: 12,
    gap: 6,
    backgroundColor: "#F8FAFC",
  },
  sectionLabel: {
    fontSize: 11,
    fontWeight: "700",
    color: "#64748B",
  },
  mono: {
    fontSize: 12,
    fontFamily: "monospace",
    color: "#334155",
  },
  errorText: {
    fontSize: 12,
    color: "#B91C1C",
  },
});
