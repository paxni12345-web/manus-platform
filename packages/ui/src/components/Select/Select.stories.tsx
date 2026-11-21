import type { ComponentType, ReactNode } from "react";
import { Select, type SelectOption, type SelectProps } from "./Select";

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

const sampleOptions: SelectOption[] = [
  { value: "apple", label: "Apple" },
  { value: "banana", label: "Banana" },
  { value: "cherry", label: "Cherry" },
  { value: "durian", label: "Durian", disabled: true },
];

const meta: Meta<SelectProps> = {
  title: "Components/Select",
  component: Select,
};

export default meta;
type Story = StoryObj<SelectProps>;

export const Default: Story = {
  args: {
    label: "Favorite fruit",
    options: sampleOptions,
    defaultValue: "banana",
  },
};

export const States: Story = {
  render: () => (
    <div className="flex max-w-xs flex-col gap-4">
      <Select label="Unselected" options={sampleOptions} placeholder="Choose fruit..." />
      <Select label="Disabled" options={sampleOptions} defaultValue="apple" disabled />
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
    label: "Environment",
    options: [
      { value: "prod", label: "Production" },
      { value: "staging", label: "Staging" },
      { value: "dev", label: "Development" },
    ],
    defaultValue: "staging",
  },
};

export const ThaiLongText: Story = {
  args: {
    label: "เลือกหน่วยงานที่รับผิดชอบ",
    options: [
      { value: "ops", label: "ฝ่ายปฏิบัติการและบริหารจัดการโครงสร้างพื้นฐาน" },
      { value: "eng", label: "ฝ่ายวิศวกรรมซอฟต์แวร์และสถาปัตยกรรมระบบ" },
      { value: "sec", label: "ฝ่ายความมั่นคงปลอดภัยสารสนเทศและการปฏิบัติตามกฎระเบียบ" },
    ],
    defaultValue: "eng",
  },
};
