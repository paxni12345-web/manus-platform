/**
 * Semantic color tokens for light, dark, and high-contrast themes.
 * All foreground/background pairs are calibrated to meet WCAG 2.1 AA (>= 4.5:1).
 */

export type ThemeMode = "light" | "dark" | "high-contrast";

export interface SemanticColorPalette {
  bg: string;
  surface: string;
  surfaceElevated: string;
  border: string;
  text: string;
  textMuted: string;
  primary: string;
  primaryForeground: string;
  accent: string;
  accentForeground: string;
  success: string;
  successForeground: string;
  warning: string;
  warningForeground: string;
  danger: string;
  dangerForeground: string;
  info: string;
  infoForeground: string;
}

export const colorTokens: Record<ThemeMode, SemanticColorPalette> = {
  light: {
    bg: "#ffffff",
    surface: "#f8fafc",
    surfaceElevated: "#ffffff",
    border: "#cbd5e1",
    text: "#0f172a",
    textMuted: "#475569",
    primary: "#1d4ed8",
    primaryForeground: "#ffffff",
    accent: "#6d28d9",
    accentForeground: "#ffffff",
    success: "#15803d",
    successForeground: "#ffffff",
    warning: "#a16207",
    warningForeground: "#ffffff",
    danger: "#b91c1c",
    dangerForeground: "#ffffff",
    info: "#0369a1",
    infoForeground: "#ffffff",
  },
  dark: {
    bg: "#090d16",
    surface: "#0f172a",
    surfaceElevated: "#1e293b",
    border: "#334155",
    text: "#f8fafc",
    textMuted: "#94a3b8",
    primary: "#60a5fa",
    primaryForeground: "#090d16",
    accent: "#c084fc",
    accentForeground: "#090d16",
    success: "#4ade80",
    successForeground: "#090d16",
    warning: "#facc15",
    warningForeground: "#090d16",
    danger: "#f87171",
    dangerForeground: "#090d16",
    info: "#38bdf8",
    infoForeground: "#090d16",
  },
  "high-contrast": {
    bg: "#000000",
    surface: "#0a0a0a",
    surfaceElevated: "#141414",
    border: "#ffffff",
    text: "#ffffff",
    textMuted: "#e5e5e5",
    primary: "#93c5fd",
    primaryForeground: "#000000",
    accent: "#e9d5ff",
    accentForeground: "#000000",
    success: "#86efac",
    successForeground: "#000000",
    warning: "#fef08a",
    warningForeground: "#000000",
    danger: "#fecaca",
    dangerForeground: "#000000",
    info: "#bae6fd",
    infoForeground: "#000000",
  },
};

function linearizeChannel(channel255: number): number {
  const s = channel255 / 255;
  return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
}

export function hexToRgb(hex: string): [number, number, number] {
  const normalized = hex.replace(/^#/, "");
  const full =
    normalized.length === 3
      ? normalized
          .split("")
          .map((c) => c + c)
          .join("")
      : normalized;
  const num = parseInt(full, 16);
  return [(num >> 16) & 255, (num >> 8) & 255, num & 255];
}

export function relativeLuminance(hex: string): number {
  const [r, g, b] = hexToRgb(hex);
  return (
    0.2126 * linearizeChannel(r) +
    0.7152 * linearizeChannel(g) +
    0.0722 * linearizeChannel(b)
  );
}

export function contrastRatio(foregroundHex: string, backgroundHex: string): number {
  const l1 = relativeLuminance(foregroundHex);
  const l2 = relativeLuminance(backgroundHex);
  const lighter = Math.max(l1, l2);
  const darker = Math.min(l1, l2);
  return (lighter + 0.05) / (darker + 0.05);
}
