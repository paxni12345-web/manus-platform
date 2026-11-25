import type { Locale } from "@agent/contracts";
import { useRef, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";

export interface ComposerProps {
  readonly locale?: Locale;
  readonly disabled?: boolean;
  readonly placeholder?: string;
  readonly onSend: (text: string) => Promise<void> | void;
  readonly onAttach?: () => Promise<void> | void;
}

export interface KeyEventLike {
  readonly key?: string;
  readonly keyCode?: number;
  readonly shiftKey?: boolean;
  readonly isComposing?: boolean;
  readonly nativeEvent?: {
    readonly key?: string;
    readonly keyCode?: number;
    readonly isComposing?: boolean;
  };
}

/**
 * Guard against premature submit during Thai/CJK IME composition.
 * Returns true only when Enter is pressed without Shift and no IME composition is active.
 */
export function shouldSubmitOnKeyPress(event: KeyEventLike, composingActive: boolean): boolean {
  if (composingActive) return false;
  const key = event.nativeEvent?.key ?? event.key;
  const keyCode = event.nativeEvent?.keyCode ?? event.keyCode;
  const isComposing = Boolean(event.nativeEvent?.isComposing ?? event.isComposing);

  if (isComposing || keyCode === 229 || key === "Process") {
    return false;
  }
  return key === "Enter" && !event.shiftKey;
}

export function Composer({
  locale = "th",
  disabled = false,
  placeholder,
  onSend,
  onAttach,
}: ComposerProps) {
  const [text, setText] = useState("");
  const isComposingRef = useRef(false);

  const resolvedPlaceholder =
    placeholder ?? (locale === "th" ? "พิมพ์ข้อความถึงเอเจนต์..." : "Message the agent...");

  const handleSubmit = () => {
    const trimmed = text.trim();
    if (!trimmed || disabled || isComposingRef.current) return;
    setText("");
    void onSend(trimmed);
  };

  return (
    <View testID="composer" style={styles.container}>
      {onAttach ? (
        <Pressable
          testID="composer-attach"
          accessibilityRole="button"
          accessibilityLabel={locale === "th" ? "แนบไฟล์" : "Attach file"}
          disabled={disabled}
          onPress={() => void onAttach()}
          style={styles.attachButton}
        >
          <Text style={styles.attachText}>+</Text>
        </Pressable>
      ) : null}

      <TextInput
        testID="composer-input"
        style={styles.input}
        value={text}
        editable={!disabled}
        multiline
        placeholder={resolvedPlaceholder}
        placeholderTextColor="#94A3B8"
        onChangeText={setText}
        onSubmitEditing={() => {
          if (!isComposingRef.current) handleSubmit();
        }}
        onKeyPress={(e) => {
          if (shouldSubmitOnKeyPress(e as unknown as KeyEventLike, isComposingRef.current)) {
            handleSubmit();
          }
        }}
        {...({
          onCompositionStart: () => {
            isComposingRef.current = true;
          },
          onCompositionEnd: () => {
            isComposingRef.current = false;
          },
        } as Record<string, unknown>)}
      />

      <Pressable
        testID="composer-send"
        accessibilityRole="button"
        accessibilityLabel={locale === "th" ? "ส่ง" : "Send"}
        disabled={disabled || !text.trim()}
        onPress={handleSubmit}
        style={[styles.sendButton, (disabled || !text.trim()) && styles.sendDisabled]}
      >
        <Text style={styles.sendText}>{locale === "th" ? "ส่ง" : "Send"}</Text>
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flexDirection: "row",
    alignItems: "flex-end",
    gap: 8,
    padding: 10,
    backgroundColor: "#FFFFFF",
    borderTopWidth: 1,
    borderTopColor: "#E2E8F0",
  },
  attachButton: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: "#F1F5F9",
    alignItems: "center",
    justifyContent: "center",
  },
  attachText: {
    fontSize: 20,
    color: "#334155",
  },
  input: {
    flex: 1,
    minHeight: 38,
    maxHeight: 120,
    borderRadius: 18,
    borderWidth: 1,
    borderColor: "#CBD5E1",
    paddingHorizontal: 14,
    paddingVertical: 8,
    fontSize: 15,
    color: "#0F172A",
  },
  sendButton: {
    paddingHorizontal: 14,
    height: 36,
    borderRadius: 18,
    backgroundColor: "#1D4ED8",
    alignItems: "center",
    justifyContent: "center",
  },
  sendDisabled: {
    backgroundColor: "#94A3B8",
  },
  sendText: {
    color: "#FFFFFF",
    fontSize: 14,
    fontWeight: "600",
  },
});
