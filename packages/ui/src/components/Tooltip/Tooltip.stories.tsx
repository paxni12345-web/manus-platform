import type { ComponentType, ReactNode } from "react";
import { Tooltip, type TooltipProps } from "./Tooltip";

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

const meta: Meta<TooltipProps> = {
  title: "Components/Tooltip",
  component: Tooltip,
};

export default meta;

export const Default: StoryObj<TooltipProps> = {
  render: () => (
    <div className="p-10">
      <Tooltip content="Copy command to clipboard" placement="top">
        <button type="button" className="rounded-md border border-border px-3 py-1.5 text-sm">
          Hover or focus me
        </button>
      </Tooltip>
    </div>
  ),
};

export const VariantsAndStates: StoryObj<TooltipProps> = {
  render: () => (
    <div className="flex flex-wrap gap-6 p-12">
      <Tooltip content="Top tooltip" placement="top" delay={0}>
        <button type="button" className="rounded border border-border px-3 py-1 text-sm">
          Top
        </button>
      </Tooltip>
      <Tooltip content="Bottom tooltip" placement="bottom" delay={0}>
        <button type="button" className="rounded border border-border px-3 py-1 text-sm">
          Bottom
        </button>
      </Tooltip>
      <Tooltip content="Left tooltip" placement="left" delay={0}>
        <button type="button" className="rounded border border-border px-3 py-1 text-sm">
          Left
        </button>
      </Tooltip>
      <Tooltip content="Right tooltip" placement="right" delay={0}>
        <button type="button" className="rounded border border-border px-3 py-1 text-sm">
          Right
        </button>
      </Tooltip>
    </div>
  ),
};

export const DarkMode: StoryObj<TooltipProps> = {
  decorators: [
    (Story) => (
      <div className="dark bg-bg p-10 text-text rounded-lg">
        <Story />
      </div>
    ),
  ],
  render: () => (
    <Tooltip content="Dark mode tooltip" delay={0}>
      <button type="button" className="rounded border border-border px-3 py-1 text-sm">
        Focus me
      </button>
    </Tooltip>
  ),
};

export const ThaiLongText: StoryObj<TooltipProps> = {
  render: () => (
    <div className="p-12">
      <Tooltip
        content="คำอธิบายเพิ่มเติมเกี่ยวกับการตั้งค่าความปลอดภัยและการเข้าถึงข้อมูลของเวิร์กสเปซ"
        placement="bottom"
      >
        <button type="button" className="rounded border border-border px-3 py-1.5 text-sm">
          ดูรายละเอียดเพิ่มเติม
        </button>
      </Tooltip>
    </div>
  ),
};
