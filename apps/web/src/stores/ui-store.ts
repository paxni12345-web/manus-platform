/**
 * Zustand UI preference store for theme, Thai/English locale, sidebar state, and Computer tabs.
 *
 * Purpose: Centralize responsive layout, active Computer panel tab, theme, and locale ("th" default).
 * Aligns with ADR-009 (Thai default locale with English switcher) and ComputerPanel tab model.
 */

import type { Locale } from "@agent/contracts";
import { create } from "zustand";

import { DEFAULT_LOCALE, normalizeLocale } from "@/i18n/config";

export type ThemeMode = "dark" | "light" | "system";
export type ComputerTab = "terminal" | "browser" | "files" | "preview";

export interface UiStoreState {
  readonly theme: ThemeMode;
  readonly locale: Locale;
  readonly sidebarCollapsed: boolean;
  readonly computerTab: ComputerTab;
  readonly splitRatio: number;
}

export interface UiStoreActions {
  readonly setTheme: (theme: ThemeMode) => void;
  readonly setLocale: (locale: Locale | string) => void;
  readonly toggleSidebar: () => void;
  readonly setSidebarCollapsed: (collapsed: boolean) => void;
  readonly setComputerTab: (tab: ComputerTab) => void;
  readonly setSplitRatio: (ratio: number) => void;
  readonly resetUi: () => void;
}

export type UiStore = UiStoreState & UiStoreActions;

const MIN_SPLIT_RATIO = 25;
const MAX_SPLIT_RATIO = 75;

const initialUiState: UiStoreState = {
  theme: "system",
  locale: DEFAULT_LOCALE,
  sidebarCollapsed: false,
  computerTab: "terminal",
  splitRatio: 50,
};

export const useUiStore = create<UiStore>((set) => ({
  ...initialUiState,

  setTheme: (theme) => set(() => ({ theme })),

  setLocale: (locale) => set(() => ({ locale: normalizeLocale(locale) })),

  toggleSidebar: () =>
    set((state) => ({ sidebarCollapsed: !state.sidebarCollapsed })),

  setSidebarCollapsed: (collapsed) =>
    set(() => ({ sidebarCollapsed: collapsed })),

  setComputerTab: (computerTab) => set(() => ({ computerTab })),

  setSplitRatio: (ratio) =>
    set(() => ({
      splitRatio: Math.min(MAX_SPLIT_RATIO, Math.max(MIN_SPLIT_RATIO, Math.round(ratio))),
    })),

  resetUi: () => set(() => ({ ...initialUiState })),
}));
