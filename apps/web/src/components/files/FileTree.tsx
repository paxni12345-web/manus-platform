/**
 * Accessible workspace FileTree supporting folder expand/collapse and WAI-ARIA keyboard navigation.
 *
 * Purpose: Build deterministic directory hierarchies from FileRef paths with colored file icons.
 * Constraints: Zero `any`, full Arrow/Home/End/Enter/Space treeview semantics, < 245 LOC.
 */

"use client";

import type { FileRef } from "@agent/contracts";
import { clsx } from "clsx";
import { ChevronDown, ChevronRight, Folder, FolderOpen } from "lucide-react";
import { useMemo, useRef, useState, type KeyboardEvent } from "react";

import type { Locale } from "@/i18n/config";
import { getFileIconInfo } from "@/lib/file-icons";
import { formatBytes } from "@/lib/format";
import { t } from "@/lib/i18n";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

export interface FileTreeNode {
  readonly id: string;
  readonly name: string;
  readonly path: string;
  readonly type: "folder" | "file";
  readonly children: FileTreeNode[];
  readonly file?: FileRef;
}

interface VisibleTreeItem {
  readonly node: FileTreeNode;
  readonly level: number;
  readonly parentPath: string | null;
}

export interface FileTreeProps {
  readonly files?: readonly FileRef[];
  readonly selectedPath?: string | null;
  readonly onSelectFile?: (file: FileRef) => void;
  readonly locale?: Locale;
  readonly className?: string;
}

interface MutableTreeNode {
  id: string;
  name: string;
  path: string;
  type: "folder" | "file";
  children: Map<string, MutableTreeNode>;
  file?: FileRef;
}

/** Construct sorted tree nodes (folders before files) from workspace FileRef items. */
export function buildFileTree(files: readonly FileRef[]): FileTreeNode[] {
  const root = new Map<string, MutableTreeNode>();
  for (const file of files) {
    const parts = file.path.split("/").filter(Boolean);
    let currentMap = root;
    let accum = "";
    for (let i = 0; i < parts.length; i += 1) {
      const part = parts[i] ?? "";
      accum = accum ? `${accum}/${part}` : part;
      const isLeaf = i === parts.length - 1;
      let existing = currentMap.get(part);
      if (!existing) {
        existing = { id: isLeaf ? file.id : `dir:${accum}`, name: part, path: accum, type: isLeaf ? "file" : "folder", children: new Map(), ...(isLeaf ? { file } : {}) };
        currentMap.set(part, existing);
      } else if (isLeaf) {
        existing.file = file;
      }
      currentMap = existing.children;
    }
  }
  const freeze = (map: Map<string, MutableTreeNode>): FileTreeNode[] =>
    Array.from(map.values())
      .sort((a, b) => (a.type !== b.type ? (a.type === "folder" ? -1 : 1) : a.name.localeCompare(b.name)))
      .map(({ id, name, path, type, children, file }) => ({ id, name, path, type, children: freeze(children), file }));
  return freeze(root);
}

function collectFolderPaths(nodes: readonly FileTreeNode[]): string[] {
  const paths: string[] = [];
  for (const node of nodes) {
    if (node.type === "folder") paths.push(node.path, ...collectFolderPaths(node.children));
  }
  return paths;
}

function flattenVisible(
  nodes: readonly FileTreeNode[],
  expanded: ReadonlySet<string>,
  level = 1,
  parentPath: string | null = null,
): VisibleTreeItem[] {
  const items: VisibleTreeItem[] = [];
  for (const node of nodes) {
    items.push({ node, level, parentPath });
    if (node.type === "folder" && expanded.has(node.path)) {
      items.push(...flattenVisible(node.children, expanded, level + 1, node.path));
    }
  }
  return items;
}

/** Accessible workspace file tree supporting expand/collapse and keyboard treeview navigation. */
export function FileTree({
  files: filesProp,
  selectedPath = null,
  onSelectFile,
  locale: localeProp,
  className,
}: FileTreeProps) {
  const storeFiles = useTaskStore((state) => state.execution.files);
  const storeLocale = useUiStore((state) => state.locale);
  const locale = localeProp ?? storeLocale;
  const files = filesProp ?? storeFiles;

  const tree = useMemo(() => buildFileTree(files), [files]);
  const [collapsedSet, setCollapsedSet] = useState<ReadonlySet<string>>(() => new Set());
  const expanded = useMemo(
    () => new Set(collectFolderPaths(tree).filter((path) => !collapsedSet.has(path))),
    [collapsedSet, tree],
  );
  const visibleItems = useMemo(() => flattenVisible(tree, expanded), [expanded, tree]);
  const [focusedPath, setFocusedPath] = useState<string | null>(null);
  const itemRefs = useRef<Map<string, HTMLDivElement>>(new Map());

  const activeFocusPath =
    focusedPath && visibleItems.some((item) => item.node.path === focusedPath)
      ? focusedPath
      : (selectedPath ?? visibleItems[0]?.node.path ?? null);

  const toggleFolder = (path: string, expand?: boolean): void => {
    setCollapsedSet((prev) => {
      const next = new Set(prev);
      const shouldExpand = expand ?? prev.has(path);
      if (shouldExpand) next.delete(path);
      else next.add(path);
      return next;
    });
  };

  const moveFocus = (path: string | undefined): void => {
    if (!path) return;
    setFocusedPath(path);
    itemRefs.current.get(path)?.focus();
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>, index: number): void => {
    const current = visibleItems[index];
    if (!current) return;
    const { node, parentPath } = current;
    const actions: Readonly<Record<string, () => void>> = {
      ArrowDown: () => moveFocus(visibleItems[Math.min(visibleItems.length - 1, index + 1)]?.node.path),
      ArrowUp: () => moveFocus(visibleItems[Math.max(0, index - 1)]?.node.path),
      ArrowRight: () => {
        if (node.type !== "folder") return;
        if (!expanded.has(node.path)) toggleFolder(node.path, true);
        else moveFocus(node.children[0]?.path);
      },
      ArrowLeft: () => {
        if (node.type === "folder" && expanded.has(node.path)) toggleFolder(node.path, false);
        else if (parentPath) moveFocus(parentPath);
      },
      Home: () => moveFocus(visibleItems[0]?.node.path),
      End: () => moveFocus(visibleItems[visibleItems.length - 1]?.node.path),
      Enter: () => (node.type === "folder" ? toggleFolder(node.path) : node.file && onSelectFile?.(node.file)),
      " ": () => (node.type === "folder" ? toggleFolder(node.path) : node.file && onSelectFile?.(node.file)),
    };
    const handler = actions[event.key];
    if (handler) {
      event.preventDefault();
      handler();
    }
  };

  if (files.length === 0) {
    return (
      <div className={clsx("p-4 text-center text-xs text-text-muted", className)}>
        {t("computer.files.empty", locale)}
      </div>
    );
  }

  return (
    <div role="tree" aria-label={t("computer.files.treeTitle", locale)} className={clsx("flex flex-col gap-0.5 py-1", className)}>
      {visibleItems.map(({ node, level }, idx) => {
        const isFolder = node.type === "folder";
        const isExpanded = isFolder && expanded.has(node.path);
        const isSelected = !isFolder && selectedPath === node.path;
        const info = !isFolder ? getFileIconInfo(node.path, node.file?.mime) : null;
        const FileIcon = info?.icon;
        const FolderIcon = isExpanded ? FolderOpen : Folder;
        const ChevronIcon = isExpanded ? ChevronDown : ChevronRight;

        return (
          <div
            key={node.path}
            ref={(el) => {
              if (el) itemRefs.current.set(node.path, el);
              else itemRefs.current.delete(node.path);
            }}
            role="treeitem"
            aria-level={level}
            aria-expanded={isFolder ? isExpanded : undefined}
            aria-selected={!isFolder ? isSelected : undefined}
            tabIndex={activeFocusPath === node.path ? 0 : -1}
            style={{ paddingLeft: `${(level - 1) * 14 + 8}px` }}
            onClick={() => {
              setFocusedPath(node.path);
              if (isFolder) toggleFolder(node.path);
              else if (node.file) onSelectFile?.(node.file);
            }}
            onKeyDown={(e) => handleKeyDown(e, idx)}
            className={clsx(
              "flex cursor-pointer items-center gap-1.5 rounded-md py-1.5 pr-2 text-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent",
              isSelected ? "bg-primary/10 font-medium text-primary" : "text-text hover:bg-surface-elevated",
            )}
          >
            {isFolder ? (
              <>
                <ChevronIcon className="h-3.5 w-3.5 shrink-0 text-text-muted" aria-hidden="true" />
                <FolderIcon className="h-4 w-4 shrink-0 text-amber-500" aria-hidden="true" />
              </>
            ) : (
              <>
                <span className="w-3.5 shrink-0" aria-hidden="true" />
                {FileIcon && <FileIcon className={clsx("h-4 w-4 shrink-0", info?.colorClass)} aria-hidden="true" />}
              </>
            )}
            <span className="min-w-0 flex-1 truncate">{node.name}</span>
            {node.file && (
              <span className="shrink-0 font-mono text-[11px] text-text-muted">{formatBytes(node.file.size, locale)}</span>
            )}
          </div>
        );
      })}
    </div>
  );
}
