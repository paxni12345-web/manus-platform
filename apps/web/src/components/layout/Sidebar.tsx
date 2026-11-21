/**
 * Application navigation sidebar showing primary links, New Task action, and live recent task list.
 *
 * Purpose: Render collapsible desktop navigation and responsive mobile slide-over drawer with live task statuses.
 * Constraints: Zero `any`, accessible navigation landmarks, strict LOC < 240.
 */

"use client";

import type { TaskStatus, TaskSummary } from "@agent/contracts";
import { clsx } from "clsx";
import {
  Activity, Bot, Brain, CalendarClock, Home, LayoutTemplate, ListTodo, LogIn, LogOut,
  PanelLeftClose, PanelLeftOpen, Plug, Plus, Settings, Sparkles, Users, X,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import type { Locale } from "@/i18n/config";
import { apiClient } from "@/lib/api-client";
import { isFeatureEnabled } from "@/lib/feature-flags";
import { formatRelativeTime } from "@/lib/format";
import { t } from "@/lib/i18n";
import { useAuthStore } from "@/stores/auth-store";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

const FOCUS_RING = "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent";

const STATUS_DOT_CLASS: Readonly<Record<TaskStatus, string>> = {
  queued: "bg-info animate-pulse",
  running: "bg-success animate-pulse",
  waiting_user: "bg-warning animate-pulse",
  done: "bg-success",
  failed: "bg-danger",
  cancelled: "bg-text-muted",
};

export interface SidebarProps {
  readonly tasks?: readonly TaskSummary[];
  readonly activeTaskId?: string | null;
  readonly collapsed?: boolean;
  readonly onToggleCollapse?: () => void;
  readonly mobileOpen?: boolean;
  readonly onMobileClose?: () => void;
  readonly onNewTask?: () => void;
  readonly locale?: Locale;
  readonly className?: string;
}

/** Merge fetched or passed task list with live activeTask + execution status updates. */
function buildTaskItems(
  baseTasks: readonly TaskSummary[],
  activeTask: TaskSummary | null,
  liveTaskId: string | null,
  liveStatus: TaskStatus,
): readonly TaskSummary[] {
  const merged =
    activeTask && !baseTasks.some((item) => item.id === activeTask.id)
      ? [activeTask, ...baseTasks]
      : baseTasks;
  return merged.map((item) => (liveTaskId === item.id ? { ...item, status: liveStatus } : item));
}

/** Persistent desktop sidebar and mobile drawer navigation for tasks and settings. */
export function Sidebar({
  tasks: tasksProp,
  activeTaskId: activeTaskIdProp,
  collapsed: collapsedProp,
  onToggleCollapse,
  mobileOpen = false,
  onMobileClose,
  onNewTask,
  locale: localeProp,
  className,
}: SidebarProps) {
  const pathname = usePathname() ?? "/";
  const storeLocale = useUiStore((s) => s.locale);
  const storeCollapsed = useUiStore((s) => s.sidebarCollapsed);
  const toggleStoreSidebar = useUiStore((s) => s.toggleSidebar);
  const activeTask = useTaskStore((s) => s.activeTask);
  const liveTaskId = useTaskStore((s) => s.execution.taskId);
  const liveStatus = useTaskStore((s) => s.execution.status);
  const user = useAuthStore((s) => s.user);
  const authStatus = useAuthStore((s) => s.status);
  const logout = useAuthStore((s) => s.logout);

  const [fetchedTasks, setFetchedTasks] = useState<readonly TaskSummary[]>([]);
  const locale = localeProp ?? storeLocale;
  const collapsed = collapsedProp ?? storeCollapsed;
  const activeTaskId = activeTaskIdProp ?? activeTask?.id ?? liveTaskId;

  useEffect(() => {
    if (tasksProp !== undefined || authStatus !== "authenticated") return;
    let active = true;
    void apiClient.listTasks({ limit: 15 }).then((page) => {
      if (active) setFetchedTasks(page.items);
    }).catch(() => undefined);
    return () => { active = false; };
  }, [tasksProp, authStatus]);

  const recentTasks = useMemo(
    () => buildTaskItems(tasksProp ?? fetchedTasks, activeTask, liveTaskId, liveStatus),
    [tasksProp, fetchedTasks, activeTask, liveTaskId, liveStatus],
  );

  const navItems = [
    { href: "/", label: t("nav.home", locale), icon: Home },
    { href: "/tasks", label: t("nav.tasks", locale), icon: ListTodo },
    ...(isFeatureEnabled("connectors") ? [{ href: "/connectors", label: "Connectors", icon: Plug }] : []),
    ...(isFeatureEnabled("skills") ? [{ href: "/skills", label: "Skills", icon: Sparkles }] : []),
    ...(isFeatureEnabled("memory") ? [{ href: "/memory", label: "Memory", icon: Brain }] : []),
    ...(isFeatureEnabled("schedules") ? [{ href: "/schedules", label: "Schedules", icon: CalendarClock }] : []),
    ...(isFeatureEnabled("templates") ? [{ href: "/templates", label: "Templates", icon: LayoutTemplate }] : []),
    ...(isFeatureEnabled("org") ? [{ href: "/org", label: "Organization", icon: Users }] : []),
    { href: "/usage", label: t("nav.usage", locale), icon: Activity },
    { href: "/settings", label: t("nav.settings", locale), icon: Settings },
  ] as const;

  const content = (
    <div className="flex h-full flex-col bg-surface text-text">
      <div className="flex h-14 items-center justify-between border-b border-border px-3">
        <Link href="/" onClick={onMobileClose} className={clsx("flex min-w-0 items-center gap-2 rounded-md", FOCUS_RING)}>
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-primary text-primary-foreground">
            <Bot className="h-4 w-4" aria-hidden="true" />
          </span>
          {!collapsed && <span className="truncate text-sm font-semibold">{t("common.appName", locale)}</span>}
        </Link>
        <button
          type="button"
          onClick={mobileOpen && onMobileClose ? onMobileClose : (onToggleCollapse ?? toggleStoreSidebar)}
          aria-label={mobileOpen ? t("common.close", locale) : t("nav.toggleSidebar", locale)}
          aria-expanded={!collapsed}
          className={clsx("inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-md text-text-muted hover:bg-surface-elevated hover:text-text", FOCUS_RING)}
        >
          {mobileOpen ? <X className="h-4 w-4" aria-hidden="true" /> : collapsed ? <PanelLeftOpen className="h-4 w-4" aria-hidden="true" /> : <PanelLeftClose className="h-4 w-4" aria-hidden="true" />}
        </button>
      </div>

      <div className="p-3">
        <Link
          href="/"
          onClick={() => { onNewTask?.(); onMobileClose?.(); }}
          className={clsx("flex h-9 items-center justify-center gap-2 rounded-md bg-primary px-3 text-sm font-medium text-primary-foreground shadow-sm transition-colors hover:bg-primary/90", FOCUS_RING)}
        >
          <Plus className="h-4 w-4 shrink-0" aria-hidden="true" />
          {!collapsed && <span>{t("nav.newTask", locale)}</span>}
        </Link>
      </div>

      <nav aria-label={t("nav.home", locale)} className="space-y-0.5 px-2">
        {navItems.map(({ href, label, icon: Icon }) => {
          const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
          return (
            <Link
              key={href}
              href={href}
              onClick={onMobileClose}
              title={collapsed ? label : undefined}
              aria-current={active ? "page" : undefined}
              className={clsx(
                "flex h-9 items-center gap-2.5 rounded-md px-2.5 text-sm transition-colors",
                FOCUS_RING,
                active ? "bg-surface-elevated font-medium text-text" : "text-text-muted hover:bg-surface-elevated/70 hover:text-text",
                collapsed && "justify-center px-0",
              )}
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
              {!collapsed && <span className="truncate">{label}</span>}
            </Link>
          );
        })}
      </nav>

      {!collapsed && (
        <div className="mt-4 flex min-h-0 flex-1 flex-col border-t border-border/70 pt-3">
          <p className="px-4 pb-2 text-xs font-medium text-text-muted">{t("home.recentTasksTitle", locale)}</p>
          <ul className="flex-1 space-y-0.5 overflow-y-auto px-2 pb-3">
            {recentTasks.length === 0 ? (
              <li className="px-2 py-3 text-xs text-text-muted">{t("task.list.empty", locale)}</li>
            ) : recentTasks.map((task) => {
              const selected = task.id === activeTaskId;
              const statusLabel = t(`task.status.${task.status}`, locale);
              return (
                <li key={task.id}>
                  <Link
                    href={`/tasks/${task.id}`}
                    onClick={onMobileClose}
                    aria-current={selected ? "page" : undefined}
                    className={clsx("flex items-start gap-2 rounded-md px-2.5 py-2 text-xs transition-colors", FOCUS_RING, selected ? "bg-surface-elevated text-text" : "text-text-muted hover:bg-surface-elevated/60 hover:text-text")}
                  >
                    <span title={statusLabel} aria-label={statusLabel} className={clsx("mt-1 h-2 w-2 shrink-0 rounded-full", STATUS_DOT_CLASS[task.status])} />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate font-medium text-text">{task.title}</span>
                      <span className="block truncate text-[11px] text-text-muted">
                        {statusLabel} · {formatRelativeTime(task.created_at, locale)}
                      </span>
                    </span>
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      )}

      <div className="mt-auto border-t border-border p-2">
        {user ? (
          <div className="flex items-center justify-between gap-2 rounded-md px-2 py-1.5">
            {!collapsed && (
              <div className="min-w-0">
                <p className="truncate text-xs font-medium text-text">{user.name}</p>
                <p className="truncate text-[11px] text-text-muted">{user.email}</p>
              </div>
            )}
            <button
              type="button"
              onClick={() => void logout()}
              aria-label={t("nav.logout", locale)}
              title={t("nav.logout", locale)}
              className={clsx("inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-md text-text-muted hover:bg-surface-elevated hover:text-text", FOCUS_RING)}
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        ) : (
          <Link href="/login" onClick={onMobileClose} className={clsx("flex h-9 items-center gap-2 rounded-md px-2.5 text-sm text-text-muted hover:bg-surface-elevated hover:text-text", FOCUS_RING, collapsed && "justify-center px-0")}>
            <LogIn className="h-4 w-4 shrink-0" aria-hidden="true" />
            {!collapsed && <span>{t("nav.login", locale)}</span>}
          </Link>
        )}
      </div>
    </div>
  );

  return (
    <>
      <aside aria-label={t("nav.tasks", locale)} className={clsx("hidden shrink-0 border-r border-border transition-[width] duration-150 md:block", collapsed ? "w-16" : "w-64", className)}>
        {content}
      </aside>
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex md:hidden" role="dialog" aria-modal="true">
          <div className="relative z-10 h-full w-72 max-w-[85vw] border-r border-border shadow-xl">{content}</div>
          <button type="button" tabIndex={-1} aria-label={t("common.close", locale)} onClick={onMobileClose} className="flex-1 bg-black/50 backdrop-blur-sm" />
        </div>
      )}
    </>
  );
}
