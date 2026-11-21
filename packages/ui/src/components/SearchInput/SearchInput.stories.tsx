import type { ComponentType, ReactNode } from "react";
import { SearchInput, type SearchInputProps } from "./SearchInput";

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

const meta: Meta<SearchInputProps> = {
  title: "Components/SearchInput",
  component: SearchInput,
};

export default meta;
type Story = StoryObj<SearchInputProps>;

export const Default: Story = {
  args: {
    label: "Search documents",
    placeholder: "Type to search...",
  },
};

export const Sizes: Story = {
  render: () => (
    <div className="flex max-w-md flex-col gap-4">
      <SearchInput size="sm" label="Small" defaultValue="alpha" />
      <SearchInput size="md" label="Medium" defaultValue="beta" />
      <SearchInput size="lg" label="Large" defaultValue="gamma" />
      <SearchInput label="Disabled" defaultValue="locked" disabled />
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
    label: "Search workspace",
    defaultValue: "analytics",
  },
};

export const ThaiLongText: Story = {
  args: {
    label: "ค้นหาเอกสารในระบบ",
    placeholder: "พิมพ์คำค้นหา เช่น รายงานประจำปีหรือข้อมูลผู้ใช้งาน...",
    defaultValue: "การจัดการข้อมูลและรายงานสรุปผลประจำไตรมาสที่ 4 สำหรับผู้ดูแลระบบ",
    clearLabel: "ล้างคำค้นหา",
  },
};
