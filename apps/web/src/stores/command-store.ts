/**
 * Zustand store for the global Cmd+K / Ctrl+K command palette registry.
 *
 * Purpose: Manage command palette visibility, search query, and dynamic action registration.
 */

import { create } from "zustand";

export interface CommandAction {
  readonly id: string;
  readonly label: string;
  readonly group?: string;
  readonly shortcut?: string;
  readonly keywords?: readonly string[];
  readonly run: () => void;
}

export interface CommandStoreState {
  readonly open: boolean;
  readonly query: string;
  readonly actions: readonly CommandAction[];
}

export interface CommandStoreActions {
  readonly setOpen: (open: boolean) => void;
  readonly toggle: () => void;
  readonly setQuery: (query: string) => void;
  readonly registerAction: (action: CommandAction) => () => void;
  readonly registerActions: (actions: readonly CommandAction[]) => () => void;
  readonly unregisterAction: (id: string) => void;
  readonly reset: () => void;
}

export type CommandStore = CommandStoreState & CommandStoreActions;

const initialState: CommandStoreState = {
  open: false,
  query: "",
  actions: [],
};

export const useCommandStore = create<CommandStore>((set) => ({
  ...initialState,

  setOpen: (open) => set((state) => ({ open, query: open ? state.query : "" })),

  toggle: () => set((state) => ({ open: !state.open, query: state.open ? "" : state.query })),

  setQuery: (query) => set(() => ({ query })),

  registerAction: (action) => {
    set((state) => ({
      actions: [...state.actions.filter((a) => a.id !== action.id), action],
    }));
    return () => {
      set((state) => ({
        actions: state.actions.filter((a) => a.id !== action.id),
      }));
    };
  },

  registerActions: (actions) => {
    const ids = new Set(actions.map((a) => a.id));
    set((state) => ({
      actions: [...state.actions.filter((a) => !ids.has(a.id)), ...actions],
    }));
    return () => {
      set((state) => ({
        actions: state.actions.filter((a) => !ids.has(a.id)),
      }));
    };
  },

  unregisterAction: (id) =>
    set((state) => ({
      actions: state.actions.filter((a) => a.id !== id),
    })),

  reset: () => set(() => ({ ...initialState })),
}));
