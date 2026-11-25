import type { FileRef, Locale } from "@agent/contracts";
import { Pressable, StyleSheet, Text, View } from "react-native";

import { formatBytes } from "@/lib/format";

export interface FileRowProps {
  readonly file: FileRef;
  readonly locale?: Locale;
  readonly onOpen?: (file: FileRef) => void;
  readonly onShare?: (file: FileRef) => void;
}

export function FileRow({ file, locale = "th", onOpen, onShare }: FileRowProps) {
  const name = file.path.split("/").pop() ?? file.path;

  return (
    <View testID={`file-row-${file.id}`} style={styles.row}>
      <View style={styles.info}>
        <Text style={styles.name} numberOfLines={1}>
          {name}
        </Text>
        <Text style={styles.meta}>
          {file.mime} · {formatBytes(file.size, locale)}
        </Text>
      </View>

      <View style={styles.actions}>
        {onOpen ? (
          <Pressable
            accessibilityRole="button"
            onPress={() => onOpen(file)}
            style={styles.actionBtn}
          >
            <Text style={styles.actionText}>{locale === "th" ? "เปิด" : "Open"}</Text>
          </Pressable>
        ) : null}
        {onShare ? (
          <Pressable
            accessibilityRole="button"
            onPress={() => onShare(file)}
            style={styles.actionBtn}
          >
            <Text style={styles.actionText}>{locale === "th" ? "แชร์" : "Share"}</Text>
          </Pressable>
        ) : null}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  row: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    padding: 12,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: "#E2E8F0",
    backgroundColor: "#FFFFFF",
    gap: 10,
  },
  info: { flex: 1, gap: 2 },
  name: { fontSize: 14, fontWeight: "600", color: "#0F172A" },
  meta: { fontSize: 12, color: "#64748B" },
  actions: { flexDirection: "row", gap: 6 },
  actionBtn: {
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 8,
    backgroundColor: "#EFF6FF",
  },
  actionText: { fontSize: 12, fontWeight: "600", color: "#1D4ED8" },
});
