import type { ReactNode } from "react";
import { DataTable, type DataTableColumn, type DataTableProps } from "./DataTable";

type Row = { id: string; name: string; role: string; score: number };

type Meta<T> = {
  title: string;
  component: (props: T) => ReactNode;
  args?: Partial<T>;
};

type StoryObj<T> = {
  args?: Partial<T>;
  render?: (args: T) => ReactNode;
};

const COLUMNS: DataTableColumn<Row>[] = [
  { key: "name", header: "Name", sortable: true },
  { key: "role", header: "Role", sortable: true },
  { key: "score", header: "Score", sortable: true },
];

const ROWS: Row[] = [
  { id: "1", name: "Alice", role: "Engineer", score: 94 },
  { id: "2", name: "Bob", role: "Designer", score: 88 },
  { id: "3", name: "Somchai", role: "Lead", score: 97 },
];

const meta: Meta<DataTableProps<Row>> = {
  title: "Components/DataTable",
  component: DataTable,
  args: {
    data: ROWS,
    columns: COLUMNS,
    selectable: true,
    height: 260,
  },
};

export default meta;

export const Default: StoryObj<DataTableProps<Row>> = {};

export const DarkMode: StoryObj<DataTableProps<Row>> = {
  render: () => (
    <div className="dark bg-bg p-4 rounded-lg" data-theme="dark">
      <DataTable data={ROWS} columns={COLUMNS} selectable height={220} />
    </div>
  ),
};

export const ThaiLongText: StoryObj<DataTableProps<Row>> = {
  args: {
    filterPlaceholder: "ค้นหาข้อมูลพนักงานในระบบ...",
    data: [
      {
        id: "1",
        name: "นายสมชาย ใจดี (หัวหน้าฝ่ายพัฒนาระบบสารสนเทศองค์กร)",
        role: "ผู้บริหารโครงการเทคโนโลยีดิจิทัล",
        score: 99,
      },
      {
        id: "2",
        name: "นางสาวสุดารัตน์ รักเรียน (นักวิเคราะห์ระบบอาวุโส)",
        role: "วิศวกรซอฟต์แวร์อาวุโส",
        score: 95,
      },
    ],
  },
};
