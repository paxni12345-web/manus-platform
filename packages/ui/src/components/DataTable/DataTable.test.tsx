import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { DataTable, type DataTableColumn } from "./DataTable";

type Item = { id: string; name: string; count: number };

const COLUMNS: DataTableColumn<Item>[] = [
  { key: "name", header: "Name", sortable: true },
  { key: "count", header: "Count", sortable: true },
];

describe("DataTable", () => {
  it("sorts columns, filters rows, and supports row selection", async () => {
    const user = userEvent.setup();
    const onSelectionChange = vi.fn();
    const data: Item[] = [
      { id: "1", name: "Charlie", count: 30 },
      { id: "2", name: "Alice", count: 10 },
      { id: "3", name: "Bob", count: 20 },
    ];

    const { container } = render(
      <DataTable
        data={data}
        columns={COLUMNS}
        selectable
        onSelectionChange={onSelectionChange}
        height={240}
      />,
    );

    // Sort ascending by Name
    await user.click(screen.getByRole("button", { name: "Name" }));
    const headers = screen.getAllByRole("columnheader");
    expect(headers[1]).toHaveAttribute("aria-sort", "ascending");

    const rowsAsc = screen.getAllByRole("row").slice(1);
    expect(rowsAsc[0]).toHaveTextContent("Alice");

    // Select first row
    await user.click(screen.getByRole("checkbox", { name: "Select row 2" }));
    expect(onSelectionChange).toHaveBeenCalledWith(["2"]);

    // Filter rows
    await user.type(screen.getByRole("searchbox"), "Bob");
    expect(screen.getByText("Bob")).toBeInTheDocument();
    expect(screen.queryByText("Alice")).not.toBeInTheDocument();

    await expectNoA11yViolations(container);
  });

  it("virtualizes 10,000 rows without freezing or rendering all DOM nodes", () => {
    const largeData: Item[] = Array.from({ length: 10_000 }, (_, i) => ({
      id: String(i),
      name: `Row ${i}`,
      count: i,
    }));

    const start = performance.now();
    render(<DataTable data={largeData} columns={COLUMNS} height={400} rowHeight={40} />);
    const elapsed = performance.now() - start;

    expect(elapsed).toBeLessThan(2000);
    const renderedRows = screen.getAllByRole("row");
    // Header + virtualized window (< 30 rows, far fewer than 10,000)
    expect(renderedRows.length).toBeGreaterThan(1);
    expect(renderedRows.length).toBeLessThan(50);
  });
});
