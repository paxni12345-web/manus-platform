import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { Table, type TableColumn } from "./Table";

interface Row extends Record<string, unknown> {
  id: string;
  name: string;
  score: number;
}

const columns: Array<TableColumn<Row>> = [
  { key: "name", header: "Participant", isRowHeader: true },
  { key: "score", header: "Score", align: "right" },
];

const data: Row[] = [
  { id: "1", name: "Ada", score: 98 },
  { id: "2", name: "Grace", score: 95 },
];

describe("Table", () => {
  it("renders semantic th scope=col and scope=row elements", () => {
    const { container } = render(
      <Table caption="Scores" columns={columns} data={data} getRowKey={(r) => r.id} />,
    );

    const colHeaders = container.querySelectorAll('th[scope="col"]');
    const rowHeaders = container.querySelectorAll('th[scope="row"]');
    expect(colHeaders).toHaveLength(2);
    expect(rowHeaders).toHaveLength(2);
    expect(screen.getByText("Ada").tagName).toBe("TH");
    expect(screen.getByText("Ada")).toHaveAttribute("scope", "row");
  });

  it("renders emptyMessage when data is empty", () => {
    render(<Table columns={columns} data={[]} emptyMessage="Nothing here" />);
    expect(screen.getByText("Nothing here")).toBeInTheDocument();
  });

  it("has no accessibility violations", async () => {
    const { container } = render(
      <Table caption="ตารางคะแนน" columns={columns} data={data} getRowKey={(r) => r.id} />,
    );
    await expectNoA11yViolations(container);
  });
});
