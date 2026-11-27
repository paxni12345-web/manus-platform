"use client";

import { ChevronRight, File, Folder, FolderOpen } from "lucide-react";
import { useMemo, useRef, useState, type KeyboardEvent } from "react";
import { cn } from "../../utils/cn";
import { focusRingClass } from "../../utils/focus";
import { useControllable } from "../../utils/use-controllable";

export interface TreeNode {
  id: string;
  label: string;
  children?: TreeNode[];
  disabled?: boolean;
}

export interface TreeViewProps {
  items: TreeNode[];
  expandedIds?: string[];
  defaultExpandedIds?: string[];
  onExpandedChange?: (ids: string[]) => void;
  selectedId?: string;
  defaultSelectedId?: string;
  onSelect?: (id: string) => void;
  ariaLabel?: string;
  className?: string;
}

interface FlatNode {
  node: TreeNode;
  level: number;
  parentId: string | null;
  hasChildren: boolean;
}

function flattenVisible(
  nodes: TreeNode[],
  expandedSet: Set<string>,
  level = 1,
  parentId: string | null = null,
): FlatNode[] {
  const result: FlatNode[] = [];
  for (const node of nodes) {
    const hasChildren = Boolean(node.children && node.children.length > 0);
    result.push({ node, level, parentId, hasChildren });
    if (hasChildren && expandedSet.has(node.id) && node.children) {
      result.push(...flattenVisible(node.children, expandedSet, level + 1, node.id));
    }
  }
  return result;
}

/**
 * Accessible file/hierarchy tree implementing `role="tree"`, `role="treeitem"`,
 * and arrow-key expand/collapse/navigation.
 */
export function TreeView({
  items,
  expandedIds,
  defaultExpandedIds = [],
  onExpandedChange,
  selectedId,
  defaultSelectedId = "",
  onSelect,
  ariaLabel = "File tree",
  className,
}: TreeViewProps) {
  const [expanded, setExpanded] = useControllable<string[]>({
    value: expandedIds,
    defaultValue: defaultExpandedIds,
    onChange: onExpandedChange,
  });

  const [selected, setSelected] = useControllable<string>({
    value: selectedId,
    defaultValue: defaultSelectedId,
    onChange: onSelect,
  });

  const expandedSet = useMemo(() => new Set(expanded), [expanded]);
  const visibleNodes = useMemo(() => flattenVisible(items, expandedSet), [items, expandedSet]);

  const [focusedId, setFocusedId] = useState<string>(() => items[0]?.id ?? "");
  const itemRefs = useRef<Map<string, HTMLLIElement>>(new Map());

  const focusNode = (id: string) => {
    setFocusedId(id);
    itemRefs.current.get(id)?.focus();
  };

  const toggleExpand = (id: string) => {
    if (expandedSet.has(id)) {
      setExpanded(expanded.filter((x) => x !== id));
    } else {
      setExpanded([...expanded, id]);
    }
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLLIElement>, flat: FlatNode, idx: number) => {
    const { node, hasChildren, parentId } = flat;
    const isExpanded = expandedSet.has(node.id);

    if (event.key === "ArrowDown") {
      event.preventDefault();
      const next = visibleNodes[idx + 1];
      if (next) focusNode(next.node.id);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      const prev = visibleNodes[idx - 1];
      if (prev) focusNode(prev.node.id);
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      if (hasChildren && !isExpanded) {
        setExpanded([...expanded, node.id]);
      } else if (hasChildren && isExpanded && node.children?.[0]) {
        focusNode(node.children[0].id);
      }
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      if (hasChildren && isExpanded) {
        setExpanded(expanded.filter((x) => x !== node.id));
      } else if (parentId) {
        focusNode(parentId);
      }
    } else if (event.key === "Home") {
      event.preventDefault();
      if (visibleNodes[0]) focusNode(visibleNodes[0].node.id);
    } else if (event.key === "End") {
      event.preventDefault();
      const last = visibleNodes[visibleNodes.length - 1];
      if (last) focusNode(last.node.id);
    } else if ((event.key === "Enter" || event.key === " ") && !node.disabled) {
      event.preventDefault();
      setSelected(node.id);
      if (hasChildren) toggleExpand(node.id);
    }
  };

  const renderNodes = (nodes: TreeNode[], level = 1): React.ReactNode =>
    nodes.map((node) => {
      const hasChildren = Boolean(node.children && node.children.length > 0);
      const isExpanded = expandedSet.has(node.id);
      const isSelected = selected === node.id;
      const flatIdx = visibleNodes.findIndex((v) => v.node.id === node.id);
      const flat = visibleNodes[flatIdx];
      const isTabTarget = focusedId ? focusedId === node.id : flatIdx === 0;

      return (
        <li
          key={node.id}
          ref={(el) => {
            if (el) itemRefs.current.set(node.id, el);
            else itemRefs.current.delete(node.id);
          }}
          role="treeitem"
          tabIndex={isTabTarget ? 0 : -1}
          aria-level={level}
          aria-expanded={hasChildren ? isExpanded : undefined}
          aria-selected={isSelected}
          aria-disabled={node.disabled || undefined}
          onKeyDown={(e) => flat && handleKeyDown(e, flat, flatIdx)}
          onClick={(e) => {
            e.stopPropagation();
            if (node.disabled) return;
            setFocusedId(node.id);
            setSelected(node.id);
            if (hasChildren) toggleExpand(node.id);
          }}
          className={cn("select-none outline-none")}
        >
          <div
            style={{ paddingLeft: `${(level - 1) * 16 + 8}px` }}
            className={cn(
              "flex cursor-pointer items-center gap-1.5 rounded-sm py-1.5 pr-2 text-sm text-text",
              "hover:bg-surface",
              isSelected && "bg-primary/10 font-medium text-primary",
              node.disabled && "cursor-not-allowed opacity-40",
              focusRingClass,
            )}
          >
            {hasChildren ? (
              <ChevronRight
                aria-hidden="true"
                className={cn("h-4 w-4 shrink-0 text-text-muted transition-transform", isExpanded && "rotate-90")}
              />
            ) : (
              <span aria-hidden="true" className="w-4 shrink-0" />
            )}
            {hasChildren ? (
              isExpanded ? (
                <FolderOpen aria-hidden="true" className="h-4 w-4 shrink-0 text-primary" />
              ) : (
                <Folder aria-hidden="true" className="h-4 w-4 shrink-0 text-text-muted" />
              )
            ) : (
              <File aria-hidden="true" className="h-4 w-4 shrink-0 text-text-muted" />
            )}
            <span className="truncate">{node.label}</span>
          </div>
          {hasChildren && isExpanded && node.children ? (
            <ul role="group">{renderNodes(node.children, level + 1)}</ul>
          ) : null}
        </li>
      );
    });

  return (
    <ul
      role="tree"
      aria-label={ariaLabel}
      className={cn("rounded-lg border border-border bg-surface-elevated p-2", className)}
    >
      {renderNodes(items)}
    </ul>
  );
}
