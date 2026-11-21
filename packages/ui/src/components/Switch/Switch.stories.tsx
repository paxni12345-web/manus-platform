import type { ComponentType, ReactNode } from "react";
import { Switch, type SwitchProps } from "./Switch";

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

const meta: Meta<SwitchProps> = {
  title: "Components/Switch",
  component: Switch,
};

export default meta;
type Story = StoryObj<SwitchProps>;

export const Default: Story = {
  args: {
    label: "Enable notifications",
    description: "Receive updates when tasks complete.",
  },
};

export const States: Story = {
  render: () => (
    <div className="flex flex-col gap-4">
      <Switch label="Unchecked (md)" />
      <Switch label="Checked (md)" defaultChecked />
      <Switch size="sm" label="Small checked" defaultChecked />
      <Switch label="Disabled" defaultChecked disabled />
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
    label: "Dark theme sync",
    defaultChecked: true,
  },
};

export const ThaiLongText: Story = {
  args: {
    label: "เปิดใช้งานการแจ้งเตือนอัตโนมัติสำหรับรายงานประจำวัน",
    description: "ระบบจะส่งการแจ้งเตือนเมื่อการประมวลผลข้อมูลเสร็จสมบูรณ์หรือพบข้อผิดพลาด",
    defaultChecked: true,
  },
};
