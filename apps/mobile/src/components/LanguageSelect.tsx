import type { Locale } from "@agent/contracts";
import { Pressable, StyleSheet, Text, View } from "react-native";

export interface LanguageSelectProps {
  readonly value: Locale;
  readonly onChange: (next: Locale) => void;
}

const OPTIONS: ReadonlyArray<{ value: Locale; label: string }> = [
  { value: "th", label: "ไทย (TH)" },
  { value: "en", label: "English (EN)" },
];

export function LanguageSelect({ value, onChange }: LanguageSelectProps) {
  return (
    <View testID="language-select" style={styles.container}>
      {OPTIONS.map((opt) => {
        const active = value === opt.value;
        return (
          <Pressable
            key={opt.value}
            testID={`lang-option-${opt.value}`}
            accessibilityRole="button"
            accessibilityState={{ selected: active }}
            onPress={() => onChange(opt.value)}
            style={[styles.option, active && styles.activeOption]}
          >
            <Text style={[styles.label, active && styles.activeLabel]}>{opt.label}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flexDirection: "row",
    gap: 8,
  },
  option: {
    flex: 1,
    paddingVertical: 10,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: "#CBD5E1",
    alignItems: "center",
    backgroundColor: "#FFFFFF",
  },
  activeOption: {
    borderColor: "#1D4ED8",
    backgroundColor: "#EFF6FF",
  },
  label: {
    fontSize: 14,
    fontWeight: "600",
    color: "#334155",
  },
  activeLabel: {
    color: "#1D4ED8",
  },
});
