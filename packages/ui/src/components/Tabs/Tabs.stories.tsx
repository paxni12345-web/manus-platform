import type { ComponentType, ReactNode } from "react";
import { Tabs, type TabItem, type TabsProps } from "./Tabs";

interface Meta<T> {
  title: string;
  component: ComponentType<T>;
  decorators?: Array<(Story: () => ReactNode) => ReactNode>;
}

interface StoryObj<T> {
  args?: Partial<T>;
  render?: (args: Partial<T>) => ReactNode;
  decorators?: Array<(Story: () => ReactNode) => ReactNode>;
}

const sampleItems: TabItem[] = [
  { id: "overview", label: "Overview", content: "Project overview and metrics." },
  { id: "runs", label: "Runs", content: "Execution history and logs." },
  { id: "settings", label: "Settings", content: "Workspace configuration." },
  { id: "billing", label: "Billing", content: "Plan details.", disabled: true },
];

const meta: Meta<TabsProps> = {
  title: "Components/Tabs",
  component: Tabs,
};

export default meta;

export const Default: StoryObj<TabsProps> = {
  args: {
    items: sampleItems,
    defaultValue: "overview",
  },
};

export const VariantsAndStates: StoryObj<TabsProps> = {
  render: () => (
    <div className="space-y-6">
      <Tabs items={sampleItems} orientation="horizontal" />
      <Tabs items={sampleItems} orientation="vertical" />
    </div>
  ),
};

export const DarkMode: StoryObj<TabsProps> = {
  decorators: [
    (Story) => (
      <div className="dark bg-bg p-6 text-text rounded-lg">
        <Story />
      </div>
    ),
  ],
  render: () => <Tabs items={sampleItems} defaultValue="runs" />,
};

export const ThaiLongText: StoryObj<TabsProps> = {
  args: {
    defaultValue: "th-1",
    items: [
      {
        id: "th-1",
        label: "ภาพรวมประสิทธิภาพการทำงานของระบบ",
        content: "แสดงกราฟและตัวชี้วัดสำคัญของการประมวลผลแบบเรียลไทม์",
      },
      {
        id: "th-2",
        label: "ประวัติการดำเนินการและบันทึกข้อผิดพลาด",
        content: "รายการการทำงานทั้งหมดย้อนหลัง 30 วัน",
      },
    ],
  },
};
