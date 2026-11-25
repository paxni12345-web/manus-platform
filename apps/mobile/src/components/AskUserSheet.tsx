import type { AskUserPayload, Locale } from "@agent/contracts";
import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";

export interface AskUserSheetProps {
  readonly askUser: AskUserPayload | null;
  readonly locale?: Locale;
  readonly submitting?: boolean;
  readonly onSubmit: (answer: string) => Promise<void> | void;
}

export function AskUserSheet({
  askUser,
  locale = "th",
  submitting = false,
  onSubmit,
}: AskUserSheetProps) {
  const [freeText, setFreeText] = useState("");
  if (!askUser) return null;

  const title = locale === "th" ? "เอเจนต์ต้องการข้อมูลเพิ่มเติม" : "Agent Needs Your Input";

  const submitFreeText = () => {
    const trimmed = freeText.trim();
    if (!trimmed || submitting) return;
    setFreeText("");
    void onSubmit(trimmed);
  };

  return (
    <View testID="ask-user-sheet" style={styles.sheet}>
      <Text style={styles.title}>{title}</Text>
      <Text style={styles.question}>{askUser.question}</Text>

      {askUser.options.length > 0 ? (
        <View style={styles.options}>
          {askUser.options.map((opt) => (
            <Pressable
              key={opt}
              accessibilityRole="button"
              disabled={submitting}
              onPress={() => void onSubmit(opt)}
              style={styles.optionBtn}
            >
              <Text style={styles.optionText}>{opt}</Text>
            </Pressable>
          ))}
        </View>
      ) : null}

      {askUser.allow_free_text ? (
        <View style={styles.inputRow}>
          <TextInput
            style={styles.input}
            value={freeText}
            onChangeText={setFreeText}
            placeholder={locale === "th" ? "พิมพ์คำตอบของคุณ..." : "Type your answer..."}
            placeholderTextColor="#94A3B8"
          />
          <Pressable
            accessibilityRole="button"
            disabled={submitting || !freeText.trim()}
            onPress={submitFreeText}
            style={[styles.sendBtn, (!freeText.trim() || submitting) && styles.sendDisabled]}
          >
            <Text style={styles.sendText}>{locale === "th" ? "ส่ง" : "Send"}</Text>
          </Pressable>
        </View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  sheet: {
    backgroundColor: "#FFFFFF",
    borderTopLeftRadius: 18,
    borderTopRightRadius: 18,
    padding: 16,
    borderWidth: 1,
    borderColor: "#E2E8F0",
    gap: 10,
  },
  title: { fontSize: 15, fontWeight: "700", color: "#0F172A" },
  question: { fontSize: 14, color: "#1E293B" },
  options: { gap: 8 },
  optionBtn: {
    borderRadius: 10,
    borderWidth: 1,
    borderColor: "#CBD5E1",
    paddingVertical: 10,
    paddingHorizontal: 12,
    backgroundColor: "#F8FAFC",
  },
  optionText: { fontSize: 14, color: "#0F172A", fontWeight: "500" },
  inputRow: { flexDirection: "row", gap: 8, alignItems: "center" },
  input: {
    flex: 1,
    borderWidth: 1,
    borderColor: "#CBD5E1",
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 8,
    fontSize: 14,
  },
  sendBtn: {
    backgroundColor: "#1D4ED8",
    borderRadius: 10,
    paddingHorizontal: 14,
    paddingVertical: 10,
  },
  sendDisabled: { backgroundColor: "#94A3B8" },
  sendText: { color: "#FFFFFF", fontWeight: "600" },
});
