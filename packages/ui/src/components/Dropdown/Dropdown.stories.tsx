import type { ComponentType, ReactNode } from "react";
import { Dropdown, type DropdownItem, type DropdownProps } from "./Dropdown";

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

const sampleItems: DropdownItem[] = [
  { id: "edit", label: "Edit item" },
  { id: "duplicate", label: "Duplicate" },
  { id: "archive", label: "Archive", disabled: true },
  { id: "delete", label: "Delete", danger: true },
];

const meta: Meta<DropdownProps> = {
  title: "Components/Dropdown",
  component: Dropdown,
};

export default meta;

export const Default: StoryObj<DropdownProps> = {
  args: {
    label: "Actions",
    items: sampleItems,
  },
};

export const VariantsAndStates: StoryObj<DropdownProps> = {
  render: () => (
    <div className="flex gap-4 pb-32">
      <Dropdown label="Start aligned" items={sampleItems} align="start" />
      <Dropdown label="Disabled" items={sampleItems} disabled />
    </div>
  ),
};

export const DarkMode: StoryObj<DropdownProps> = {
  decorators: [
    (Story) => (
      <div className="dark bg-bg p-6 pb-32 text-text rounded-lg">
        <Story />
      </div>
    ),
  ],
  render: () => <Dropdown label="Dark Menu" items={sampleItems} />,
};

export const ThaiLongText: StoryObj<DropdownProps> = {
  args: {
    label: "ตัวเลือกการจัดการเอกสาร",
    items: [
      { id: "th-1", label: "ส่งออกรายงานวิเคราะห์ข้อมูลประจำเดือนเป็นไฟล์ PDF" },
      { id: "th-2", label: "แชร์ลิงก์สำหรับผู้ร่วมงานภายนอกองค์กร" },
      { id: "th-3", label: "ลบเอกสารออกจากคลังข้อมูลถาวร", danger: true },
    ],
  },
};
