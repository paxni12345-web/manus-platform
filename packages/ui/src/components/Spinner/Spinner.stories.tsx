import type { ComponentType, ReactNode } from "react";
import { Spinner, type SpinnerProps } from "./Spinner";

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

const meta: Meta<SpinnerProps> = {
  title: "Components/Spinner",
  component: Spinner,
};

export default meta;
type Story = StoryObj<SpinnerProps>;

export const Default: Story = {
  args: {
    label: "Loading data...",
    showLabel: true,
  },
};

export const Variants: Story = {
  render: () => (
    <div className="flex items-center gap-6">
      <Spinner size="sm" tone="primary" />
      <Spinner size="md" tone="muted" />
      <Spinner size="lg" tone="primary" showLabel label="Processing" />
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
    size: "lg",
    showLabel: true,
    label: "Syncing workspace...",
  },
};

export const ThaiLongText: Story = {
  args: {
    showLabel: true,
    label: "กำลังประมวลผลข้อมูลรายงานและซิงโครไนซ์กับเซิร์ฟเวอร์ กรุณารอสักครู่...",
  },
};
