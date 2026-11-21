import type { ReactNode } from "react";
import { cn } from "../../utils/cn";

export interface TableColumn<T> {
  key: string;
  header: ReactNode;
  accessor?: (row: T) => ReactNode;
  align?: "left" | "center" | "right";
  isRowHeader?: boolean;
}

export interface TableProps<T> {
  columns: Array<TableColumn<T>>;
  data: T[];
  getRowKey?: (row: T, index: number) => string;
  caption?: string;
  emptyMessage?: string;
  striped?: boolean;
  className?: string;
}

const alignClasses: Record<"left" | "center" | "right", string> = {
  left: "text-left",
  center: "text-center",
  right: "text-right",
};

/**
 * Semantic data table rendering `<th scope="col">` for column headers
 * and `<th scope="row">` for designated row-header cells.
 */
export function Table<T extends Record<string, unknown>>({
  columns,
  data,
  getRowKey,
  caption,
  emptyMessage = "No data available",
  striped = false,
  className,
}: TableProps<T>) {
  return (
    <div className={cn("w-full overflow-x-auto rounded-lg border border-border bg-surface-elevated", className)}>
      <table className="w-full border-collapse text-sm text-text">
        {caption ? (
          <caption className="border-b border-border bg-surface px-4 py-2.5 text-left text-xs font-medium text-text-muted">
            {caption}
          </caption>
        ) : null}
        <thead>
          <tr className="border-b border-border bg-surface">
            {columns.map((col) => (
              <th
                key={col.key}
                scope="col"
                className={cn(
                  "px-4 py-3 text-xs font-semibold uppercase tracking-wide text-text-muted",
                  alignClasses[col.align ?? "left"],
                )}
              >
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {data.length === 0 ? (
            <tr>
              <td colSpan={Math.max(1, columns.length)} className="px-4 py-8 text-center text-text-muted">
                {emptyMessage}
              </td>
            </tr>
          ) : (
            data.map((row, rowIndex) => {
              const key = getRowKey ? getRowKey(row, rowIndex) : String(rowIndex);
              return (
                <tr
                  key={key}
                  className={cn(
                    "transition-colors hover:bg-surface/60",
                    striped && rowIndex % 2 === 1 && "bg-surface/40",
                  )}
                >
                  {columns.map((col) => {
                    const cellContent = col.accessor
                      ? col.accessor(row)
                      : (row[col.key] as ReactNode);
                    const align = alignClasses[col.align ?? "left"];

                    if (col.isRowHeader) {
                      return (
                        <th
                          key={col.key}
                          scope="row"
                          className={cn("px-4 py-3 font-medium text-text", align)}
                        >
                          {cellContent}
                        </th>
                      );
                    }

                    return (
                      <td key={col.key} className={cn("px-4 py-3 text-text", align)}>
                        {cellContent}
                      </td>
                    );
                  })}
                </tr>
              );
            })
          )}
        </tbody>
      </table>
    </div>
  );
}
