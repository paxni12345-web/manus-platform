import { describe, expect, it, vi } from "vitest";

vi.mock("react-native", () => ({
  Pressable: "Pressable",
  StyleSheet: { create: <T extends Record<string, unknown>>(s: T) => s },
  Text: "Text",
  TextInput: "TextInput",
  View: "View",
}));

import { shouldSubmitOnKeyPress } from "./Composer";

describe("Composer Thai IME composition guard", () => {
  it("blocks submit during active IME composition (composingActive, isComposing, keyCode 229)", () => {
    expect(shouldSubmitOnKeyPress({ key: "Enter" }, true)).toBe(false);
    expect(shouldSubmitOnKeyPress({ nativeEvent: { key: "Enter", isComposing: true } }, false)).toBe(false);
    expect(shouldSubmitOnKeyPress({ nativeEvent: { key: "Enter", keyCode: 229 } }, false)).toBe(false);
    expect(shouldSubmitOnKeyPress({ nativeEvent: { key: "Process" } }, false)).toBe(false);
  });

  it("blocks Shift+Enter and allows plain Enter when composition has ended", () => {
    expect(shouldSubmitOnKeyPress({ key: "Enter", shiftKey: true }, false)).toBe(false);
    expect(shouldSubmitOnKeyPress({ nativeEvent: { key: "Enter", isComposing: false } }, false)).toBe(true);
  });
});
