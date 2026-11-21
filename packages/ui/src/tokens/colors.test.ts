import { describe, expect, it } from "vitest";
import { colorTokens, contrastRatio, type ThemeMode } from "./colors";

describe("colorTokens WCAG AA contrast", () => {
  const themes: ThemeMode[] = ["light", "dark", "high-contrast"];

  it.each(themes)("satisfies >= 4.5:1 contrast for all fg/bg pairs in %s theme", (mode) => {
    const palette = colorTokens[mode];
    const pairs: Array<[string, string, string]> = [
      ["text on bg", palette.text, palette.bg],
      ["text on surface", palette.text, palette.surface],
      ["text on surfaceElevated", palette.text, palette.surfaceElevated],
      ["textMuted on bg", palette.textMuted, palette.bg],
      ["textMuted on surface", palette.textMuted, palette.surface],
      ["primaryForeground on primary", palette.primaryForeground, palette.primary],
      ["accentForeground on accent", palette.accentForeground, palette.accent],
      ["successForeground on success", palette.successForeground, palette.success],
      ["warningForeground on warning", palette.warningForeground, palette.warning],
      ["dangerForeground on danger", palette.dangerForeground, palette.danger],
      ["infoForeground on info", palette.infoForeground, palette.info],
    ];

    for (const [label, fg, bg] of pairs) {
      const ratio = contrastRatio(fg, bg);
      expect(ratio, `${mode} ${label} (${fg} on ${bg})`).toBeGreaterThanOrEqual(4.5);
    }
  });
});
