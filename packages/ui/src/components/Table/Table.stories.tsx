import type { ComponentType, ReactNode } from "react";
import { Table, type TableColumn, type TableProps } from "./Table";

interface Meta<T = unknown> {
  title: string;
  component: ComponentType<T>;
  decorators?: Array<(Story: () => ReactNode) => ReactNode>;
}
interface StoryObj<T = unknown> {
  args?: Partial<T>;
  decorators?: Array<(Story: () => ReactNode) => ReactNode>;
  render?: () => ReactNode;
}

interface UserRow extends Record<string, unknown> {
  id: string;
  name: string;
  role: string;
  status: string;
}

const columns: Array<TableColumn<UserRow>> = [
  { key: "name", header: "Name", isRowHeader: true },
  { key: "role", header: "Role" },
  { key: "status", header: "Status", align: "right" },
];

const rows: UserRow[] = [
  { id: "1", name: "Alice Chen", role: "Admin", status: "Active" },
  { id: "2", name: "Bob Smith", role: "Editor", status: "Pending" },
  { id: "3", name: "Carol Diaz", role: "Viewer", status: "Active" },
];

const meta: Meta<TableProps<UserRow>> = {
  title: "Components/Table",
  component: Table,
};

export default meta;
type Story = StoryObj<TableProps<UserRow>>;

export const Default: Story = {
  args: {
    caption: "Team members",
    columns,
    data: rows,
    getRowKey: (r) => r.id,
  },
};

export const StripedAndEmpty: Story = {
  render: () => (
    <div className="flex flex-col gap-6">
      <Table columns={columns} data={rows} striped getRowKey={(r) => r.id} />
      <Table columns={columns} data={[]} emptyMessage="No team members found." />
    </div>
  ),
};

export const DarkMode: Story = {
  decorators: [
    (Story) => (
      <div className="dark rounded-lg bg-bg p-6 text-text">
        <Story />
      </div>
    ),
  ],
  args: {
    caption: "Active workspace users",
    columns,
    data: rows,
  },
};

export const ThaiLongText: Story = {
  args: {
    caption: "รายชื่อผู้รับผิดชอบโครงการและสถานะการดำเนินงานประจำเดือน",
    columns: [
      { key: "name", header: "ชื่อ-นามสกุล", isRowHeader: true },
      { key: "role", header: "ตำแหน่งและความรับผิดชอบ" },
      { key: "status", header: "สถานะ", align: "right" },
    ],
    data: [
      {
        id: "th1",
        name: "นางสาวสมหญิง รักเรียน",
        role: "หัวหน้าทีมวิเคราะห์ข้อมูลและวางแผนเชิงกลยุทธ์",
        status: "อนุมัติแล้ว",
      },
      {
        id: "th2",
        name: "นายสมชาย ใจดี",
        role: "วิศวกรระบบคลาวด์และความมั่นคงปลอดภัย",
        status: "รอดำเนินการ",
      },
    ],
  },
};
