import type { Locale } from "@agent/contracts";
import { Pressable, StyleSheet, Text, View } from "react-native";

export interface ErrorBannerProps {
  readonly message: string | null | undefined;
  readonly locale?: Locale;
  readonly onRetry?: () => void;
}

export function ErrorBanner({ message, locale = "th", onRetry }: ErrorBannerProps) {
  if (!message) return null;

  return (
    <View testID="error-banner" accessibilityRole="alert" style={styles.banner}>
      <Text style={styles.message}>{message}</Text>
      {onRetry ? (
        <Pressable accessibilityRole="button" onPress={onRetry} style={styles.retryBtn}>
          <Text style={styles.retryText}>{locale === "th" ? "ลองใหม่" : "Retry"}</Text>
        </Pressable>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  banner: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    backgroundColor: "#FEF2F2",
    borderColor: "#FECACA",
    borderWidth: 1,
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 10,
    gap: 10,
  },
  message: {
    flex: 1,
    fontSize: 13,
    color: "#B91C1C",
  },
  retryBtn: {
    backgroundColor: "#DC2626",
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 8,
  },
  retryText: {
    color: "#FFFFFF",
    fontSize: 12,
    fontWeight: "600",
  },
});
