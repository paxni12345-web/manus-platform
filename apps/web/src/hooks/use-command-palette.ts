/**
 * React hook wrapping the global Cmd+K / Ctrl+K command palette store.
 *
 * Purpose: Provide filtered action search, registration helpers, and action execution.
 */

"use client";

import { useCallback, useMemo } from "react";

import { useCommandStore, type CommandAction } from "@/stores/command-store";

export interface UseCommandPaletteResult {
  readonly open: boolean;
  readonly query: string;
  readonly actions: readonly CommandAction[];
  readonly filteredActions: readonly CommandAction[];
  readonly setOpen: (open: boolean) => void;
  readonly toggle: () => void;
  readonly setQuery: (query: string) => void;
  readonly registerAction: (action: CommandAction) => () => void;
  readonly registerActions: (actions: readonly CommandAction[]) => () => void;
  readonly unregisterAction: (id: string) => void;
  readonly executeAction: (id: string) => boolean;
  readonly reset: () => void;
}

function matchesQuery(action: CommandAction, normalizedQuery: string): boolean {
  if (!normalizedQuery) return true;
  if (action.label.toLowerCase().includes(normalizedQuery)) return true;
  if (action.group && action.group.toLowerCase().includes(normalizedQuery)) return true;
  if (action.keywords?.some((kw) => kw.toLowerCase().includes(normalizedQuery))) return true;
  return false;
}

/** Subscribe to command palette state and expose search/filter and execution helpers. */
export function useCommandPalette(): UseCommandPaletteResult {
  const open = useCommandStore((s) => s.open);
  const query = useCommandStore((s) => s.query);
  const actions = useCommandStore((s) => s.actions);
  const setOpen = useCommandStore((s) => s.setOpen);
  const toggle = useCommandStore((s) => s.toggle);
  const setQuery = useCommandStore((s) => s.setQuery);
  const registerAction = useCommandStore((s) => s.registerAction);
  const registerActions = useCommandStore((s) => s.registerActions);
  const unregisterAction = useCommandStore((s) => s.unregisterAction);
  const reset = useCommandStore((s) => s.reset);

  const filteredActions = useMemo(() => {
    const normalized = query.trim().toLowerCase();
    return actions.filter((action) => matchesQuery(action, normalized));
  }, [actions, query]);

  const executeAction = useCallback(
    (id: string): boolean => {
      const target = actions.find((a) => a.id === id);
      if (!target) return false;
      target.run();
      setOpen(false);
      return true;
    },
    [actions, setOpen],
  );

  return {
    open,
    query,
    actions,
    filteredActions,
    setOpen,
    toggle,
    setQuery,
    registerAction,
    registerActions,
    unregisterAction,
    executeAction,
    reset,
  };
}
