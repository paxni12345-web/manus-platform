import type { Locale } from "@agent/contracts";
import { Image, StyleSheet, Text, View } from "react-native";

import type { BrowserFrameEntry } from "@/lib/event-reducer";

export interface BrowserFrameViewProps {
  readonly frame: BrowserFrameEntry | null;
  readonly locale?: Locale;
}

export function BrowserFrameView({ frame, locale = "th" }: BrowserFrameViewProps) {
  if (!frame) return null;

  return (
    <View testID="browser-frame-view" style={styles.container}>
      <View style={styles.bar}>
        <Text style={styles.title} numberOfLines={1}>
          {frame.title || (locale === "th" ? "เบราว์เซอร์สด" : "Live Browser")}
        </Text>
        <Text style={styles.url} numberOfLines={1}>
          {frame.url}
        </Text>
      </View>
      <Image
        source={{ uri: frame.imageRef }}
        style={styles.image}
        resizeMode="contain"
        accessibilityLabel={frame.title || frame.url}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    borderRadius: 12,
    borderWidth: 1,
    borderColor: "#E2E8F0",
    backgroundColor: "#0F172A",
    overflow: "hidden",
  },
  bar: {
    backgroundColor: "#1E293B",
    paddingHorizontal: 12,
    paddingVertical: 8,
    gap: 2,
  },
  title: {
    fontSize: 12,
    fontWeight: "600",
    color: "#F8FAFC",
  },
  url: {
    fontSize: 11,
    color: "#94A3B8",
  },
  image: {
    width: "100%",
    height: 190,
    backgroundColor: "#0F172A",
  },
});
