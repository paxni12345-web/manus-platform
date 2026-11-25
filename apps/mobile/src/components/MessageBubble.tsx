import { Linking, StyleSheet, Text, View } from "react-native";

export interface MessageBubbleProps {
  readonly role: "user" | "assistant" | "system";
  readonly content: string;
  readonly streaming?: boolean;
}

export interface SanitizedSegment {
  readonly type: "text" | "link" | "code";
  readonly text: string;
  readonly href?: string;
}

const SAFE_SCHEMES = new Set(["http:", "https:", "mailto:", "tel:"]);

export function isSafeLinkUrl(rawUrl: string): boolean {
  const cleaned = rawUrl.replace(/[\u0000-\u0020\u007F]/g, "");
  if (!cleaned) return false;
  try {
    const parsed = new URL(cleaned);
    return SAFE_SCHEMES.has(parsed.protocol.toLowerCase());
  } catch {
    return false;
  }
}

/** Strip dangerous HTML tags, event handlers, and unsafe URI schemes from markdown text. */
export function sanitizeMarkdownText(raw: string): string {
  return raw
    .replace(/<script[\s\S]*?>[\s\S]*?<\/script>/gi, "")
    .replace(/<style[\s\S]*?>[\s\S]*?<\/style>/gi, "")
    .replace(/<\/?(iframe|object|embed|form|input|svg|math|meta|link|base)[^>]*>/gi, "")
    .replace(/\son[a-z]+\s*=\s*(['"]).*?\1/gi, "")
    .replace(/<[^>]+>/g, "")
    .replace(/\b(javascript|vbscript|data):[^\s)]+/gi, "[removed]");
}

/** Parse sanitized markdown into safe renderable segments (text, links, inline code). */
export function parseSafeMarkdownSegments(raw: string): SanitizedSegment[] {
  const safe = sanitizeMarkdownText(raw);
  const segments: SanitizedSegment[] = [];
  const tokenRe = /(`[^`]+`|\[([^\]]+)\]\(([^)]+)\))/g;
  let lastIndex = 0;

  for (const match of safe.matchAll(tokenRe)) {
    const idx = match.index ?? 0;
    if (idx > lastIndex) {
      segments.push({ type: "text", text: safe.slice(lastIndex, idx) });
    }
    const full = match[0];
    if (full.startsWith("`") && full.endsWith("`")) {
      segments.push({ type: "code", text: full.slice(1, -1) });
    } else {
      const label = match[2] ?? "";
      const href = match[3] ?? "";
      if (isSafeLinkUrl(href)) {
        segments.push({ type: "link", text: label, href });
      } else {
        segments.push({ type: "text", text: label });
      }
    }
    lastIndex = idx + full.length;
  }

  if (lastIndex < safe.length) {
    segments.push({ type: "text", text: safe.slice(lastIndex) });
  }
  return segments;
}

export function MessageBubble({ role, content, streaming = false }: MessageBubbleProps) {
  const segments = parseSafeMarkdownSegments(content);
  const isUser = role === "user";

  return (
    <View
      testID={`message-bubble-${role}`}
      style={[styles.container, isUser ? styles.userBubble : styles.assistantBubble]}
    >
      <Text style={[styles.text, isUser && styles.userText]}>
        {segments.map((seg, idx) => {
          if (seg.type === "code") {
            return (
              <Text key={idx} style={styles.code}>
                {seg.text}
              </Text>
            );
          }
          if (seg.type === "link" && seg.href) {
            return (
              <Text
                key={idx}
                style={[styles.link, isUser && styles.userLink]}
                onPress={() => void Linking.openURL(seg.href!)}
              >
                {seg.text}
              </Text>
            );
          }
          return <Text key={idx}>{seg.text}</Text>;
        })}
        {streaming ? " ▍" : ""}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    maxWidth: "86%",
    borderRadius: 14,
    paddingHorizontal: 14,
    paddingVertical: 10,
    marginVertical: 4,
  },
  userBubble: {
    alignSelf: "flex-end",
    backgroundColor: "#1D4ED8",
  },
  assistantBubble: {
    alignSelf: "flex-start",
    backgroundColor: "#F1F5F9",
  },
  text: {
    fontSize: 15,
    lineHeight: 21,
    color: "#0F172A",
  },
  userText: {
    color: "#FFFFFF",
  },
  code: {
    fontFamily: "monospace",
    backgroundColor: "rgba(15, 23, 42, 0.08)",
  },
  link: {
    color: "#2563EB",
    textDecorationLine: "underline",
  },
  userLink: {
    color: "#BFDBFE",
  },
});
