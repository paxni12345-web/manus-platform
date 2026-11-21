/**
 * Zustand store for in-app notifications and unread badge state.
 *
 * Purpose: Maintain live notification feed, unread count, and read/mark-all-read mutations.
 */

import { create } from "zustand";

export interface NotificationItem {
  readonly id: string;
  readonly type: string;
  readonly title: string;
  readonly body: string;
  readonly read: boolean;
  readonly created_at: string;
  readonly action_url?: string | null;
  readonly metadata?: Readonly<Record<string, unknown>>;
}

export interface NotificationStoreState {
  readonly items: readonly NotificationItem[];
  readonly unreadCount: number;
}

export interface NotificationStoreActions {
  readonly setItems: (items: readonly NotificationItem[]) => void;
  readonly addItem: (item: NotificationItem) => void;
  readonly markRead: (id: string) => void;
  readonly markAllRead: () => void;
  readonly reset: () => void;
}

export type NotificationStore = NotificationStoreState & NotificationStoreActions;

function countUnread(items: readonly NotificationItem[]): number {
  return items.reduce((acc, item) => (item.read ? acc : acc + 1), 0);
}

const initialState: NotificationStoreState = {
  items: [],
  unreadCount: 0,
};

export const useNotificationStore = create<NotificationStore>((set) => ({
  ...initialState,

  setItems: (items) =>
    set(() => ({
      items,
      unreadCount: countUnread(items),
    })),

  addItem: (item) =>
    set((state) => {
      const deduped = state.items.filter((existing) => existing.id !== item.id);
      const next = [item, ...deduped];
      return { items: next, unreadCount: countUnread(next) };
    }),

  markRead: (id) =>
    set((state) => {
      const next = state.items.map((item) =>
        item.id === id ? { ...item, read: true } : item,
      );
      return { items: next, unreadCount: countUnread(next) };
    }),

  markAllRead: () =>
    set((state) => ({
      items: state.items.map((item) => (item.read ? item : { ...item, read: true })),
      unreadCount: 0,
    })),

  reset: () => set(() => ({ ...initialState })),
}));
