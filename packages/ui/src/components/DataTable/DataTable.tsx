"use client";

import { useMemo, useRef, useState, type ReactNode } from "react";
import { useVirtualizer } from "@tanstack/react-virtual";
import { ArrowDown, ArrowUp, ArrowUpDown, Search } from "lucide-react";
import { cn } from "../../utils/cn";
import { focusRingClass } from "../../utils/focus";
import { useControllable } from "../../utils/use-controllable";

export type SortDirection = "asc" | "desc" | null;

export interface DataTableColumn<T> {
  key: string;
  header: ReactNode;
  sortable?: boolean;
  accessor?: (row: T) => string | number;
  render?: (row: T) => ReactNode;
  width?: string;
}

export interface DataTableProps<T> {
  data: T[];
  columns: DataTableColumn<T>[];
  getRowId?: (row: T, index: number) => string;
  selectable?: boolean;
  selectedIds?: string[];
  defaultSelectedIds?: string[];
  onSelectionChange?: (ids: string[]) => void;
  filterable?: boolean;
  filterPlaceholder?: string;
  rowHeight?: number;
  height?: number;
  ariaLabel?: string;
  emptyText?: string;
  className?: string;
}

/**
 * Virtualized data table supporting sorting, filtering, and row selection for large datasets.
 */
export function DataTable<T extends Record<string, unknown>>({
  data,
  columns,
  getRowId = (row, idx) => String(row.id ?? idx),
  selectable = false,
  selectedIds,
  defaultSelectedIds = [],
  onSelectionChange,
  filterable = true,
  filterPlaceholder = "Filter rows...",
  rowHeight = 44,
  height = 400,
  ariaLabel = "Data table",
  emptyText = "No matching rows",
  className,
}: DataTableProps<T>) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const [query, setQuery] = useState("");
  const [sortKey, setSortKey] = useState<string | null>(null);
  const [sortDir, setSortDir] = useState<SortDirection>(null);

  const [selected, setSelected] = useControllable<string[]>({
    value: selectedIds,
    defaultValue: defaultSelectedIds,
    onChange: onSelectionChange,
  });

  const selectedSet = useMemo(() => new Set(selected), [selected]);

  const getCellValue = (row: T, col: DataTableColumn<T>): string | number => {
    if (col.accessor) return col.accessor(row);
    const val = row[col.key];
    return typeof val === "number" ? val : String(val ?? "");
  };

  const filteredRows = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return data;
    return data.filter((row) =>
      columns.some((col) => String(getCellValue(row, col)).toLowerCase().includes(q)),
    );
  }, [data, columns, query]);

  const sortedRows = useMemo(() => {
    if (!sortKey || !sortDir) return filteredRows;
    const col = columns.find((c) => c.key === sortKey);
    if (!col) return filteredRows;
    const mult = sortDir === "asc" ? 1 : -1;
    return [...filteredRows].sort((a, b) => {
      const av = getCellValue(a, col);
      const bv = getCellValue(b, col);
      if (typeof av === "number" && typeof bv === "number") return (av - bv) * mult;
      return String(av).localeCompare(String(bv)) * mult;
    });
  }, [filteredRows, columns, sortKey, sortDir]);

  const virtualizer = useVirtualizer({
    count: sortedRows.length,
    getScrollElement: () => scrollRef.current,
    estimateSize: () => rowHeight,
    overscan: 5,
    initialRect: { width: 800, height },
  });

  const toggleSort = (key: string) => {
    if (sortKey !== key) {
      setSortKey(key);
      setSortDir("asc");
    } else if (sortDir === "asc") {
      setSortDir("desc");
    } else {
      setSortKey(null);
      setSortDir(null);
    }
  };

  const toggleRow = (id: string) => {
    const next = new Set(selectedSet);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setSelected(Array.from(next));
  };

  const toggleAll = () => {
    if (selectedSet.size === sortedRows.length && sortedRows.length > 0) {
      setSelected([]);
    } else {
      setSelected(sortedRows.map((r, i) => getRowId(r, i)));
    }
  };

  const gridCols = `${selectable ? "44px " : ""}${columns
    .map((c) => c.width ?? "minmax(120px, 1fr)")
    .join(" ")}`;

  const virtualItems = virtualizer.getVirtualItems();
  const renderedItems =
    virtualItems.length > 0
      ? virtualItems
      : sortedRows.slice(0, Math.ceil(height / rowHeight) + 5).map((_, index) => ({
          index,
          size: rowHeight,
          start: index * rowHeight,
        }));

  return (
    <div className={cn("flex flex-col gap-2 font-sans text-text", className)}>
      {filterable && (
        <div className="relative flex items-center max-w-xs">
          <Search className="pointer-events-none absolute left-2.5 h-4 w-4 text-text-muted" aria-hidden="true" />
          <input
            type="search"
            aria-label={filterPlaceholder}
            placeholder={filterPlaceholder}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className={cn(
              "w-full rounded-md border border-border bg-bg py-1.5 pl-8 pr-3 text-sm text-text placeholder:text-text-muted",
              focusRingClass,
            )}
          />
        </div>
      )}

      <div
        role="table"
        aria-label={ariaLabel}
        aria-rowcount={sortedRows.length + 1}
        className="overflow-hidden rounded-lg border border-border bg-surface-elevated"
      >
        <div role="rowgroup" className="border-b border-border bg-surface">
          <div role="row" aria-rowindex={1} className="grid items-center" style={{ gridTemplateColumns: gridCols }}>
            {selectable && (
              <div role="columnheader" className="flex items-center justify-center px-2 py-2.5">
                <input
                  type="checkbox"
                  aria-label="Select all rows"
                  checked={sortedRows.length > 0 && selectedSet.size === sortedRows.length}
                  onChange={toggleAll}
                  className={cn("h-4 w-4 rounded border-border", focusRingClass)}
                />
              </div>
            )}
            {columns.map((col) => {
              const isSorted = sortKey === col.key ? sortDir : null;
              const ariaSort =
                isSorted === "asc" ? "ascending" : isSorted === "desc" ? "descending" : "none";
              return (
                <div
                  key={col.key}
                  role="columnheader"
                  aria-sort={col.sortable ? ariaSort : undefined}
                  className="px-3 py-2.5 text-left text-xs font-semibold uppercase tracking-wide text-text-muted"
                >
                  {col.sortable ? (
                    <button
                      type="button"
                      onClick={() => toggleSort(col.key)}
                      className={cn("inline-flex items-center gap-1 hover:text-text rounded-sm", focusRingClass)}
                    >
                      <span>{col.header}</span>
                      {isSorted === "asc" ? (
                        <ArrowUp className="h-3.5 w-3.5" aria-hidden="true" />
                      ) : isSorted === "desc" ? (
                        <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />
                      ) : (
                        <ArrowUpDown className="h-3.5 w-3.5 opacity-50" aria-hidden="true" />
                      )}
                    </button>
                  ) : (
                    col.header
                  )}
                </div>
              );
            })}
          </div>
        </div>

        <div ref={scrollRef} role="rowgroup" className="overflow-auto" style={{ height }}>
          {sortedRows.length === 0 ? (
            <div role="row" className="px-4 py-8 text-center text-sm text-text-muted">
              <div role="cell">{emptyText}</div>
            </div>
          ) : (
            <div style={{ height: `${virtualizer.getTotalSize()}px`, position: "relative" }}>
              {renderedItems.map((vRow) => {
                const row = sortedRows[vRow.index];
                if (!row) return null;
                const rowId = getRowId(row, vRow.index);
                const isSelected = selectedSet.has(rowId);
                return (
                  <div
                    key={rowId}
                    role="row"
                    aria-rowindex={vRow.index + 2}
                    aria-selected={selectable ? isSelected : undefined}
                    className={cn(
                      "grid items-center border-b border-border/60 text-sm transition-colors",
                      isSelected ? "bg-primary/10" : "hover:bg-surface/70",
                    )}
                    style={{
                      gridTemplateColumns: gridCols,
                      position: "absolute",
                      top: 0,
                      left: 0,
                      width: "100%",
                      height: `${vRow.size}px`,
                      transform: `translateY(${vRow.start}px)`,
                    }}
                  >
                    {selectable && (
                      <div role="cell" className="flex items-center justify-center px-2">
                        <input
                          type="checkbox"
                          aria-label={`Select row ${rowId}`}
                          checked={isSelected}
                          onChange={() => toggleRow(rowId)}
                          className={cn("h-4 w-4 rounded border-border", focusRingClass)}
                        />
                      </div>
                    )}
                    {columns.map((col) => (
                      <div key={col.key} role="cell" className="truncate px-3">
                        {col.render ? col.render(row) : String(getCellValue(row, col))}
                      </div>
                    ))}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
