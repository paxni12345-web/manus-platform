import type { ComponentType } from "react";
import { Popover, type PopoverProps } from "./Popover";

interface Meta<T> {
  title: string;
  component: ComponentType<T>;
}

interface StoryObj<T> {
  args?: Partial<T>;
  render?: (args: T) => React.ReactNode;
}

const meta: Meta<PopoverProps> = {
  title: "Components/Popover",
  component: Popover,
};

export default meta;

export const Default: StoryObj<PopoverProps> = {
  render: () => (
    <div className="p-12">
      <Popover
        trigger={
          <button
            type="button"
            className="rounded-md border border-border bg-surface-elevated px-3 py-1.5 text-sm font-medium text-text"
          >
            Toggle popover
          </button>
        }
      >
        <p className="font-medium text-text">Quick details</p>
        <p className="mt-1 text-xs text-text-muted">
          Automatically positions and clamps inside the viewport.
        </p>
      </Popover>
    </div>
  ),
};

export const Placements: StoryObj<PopoverProps> = {
  render: () => (
    <div className="flex flex-wrap gap-6 p-12">
      <Popover
        defaultOpen
        placement="right"
        trigger={
          <button type="button" className="rounded-md border border-border px-3 py-1.5 text-sm">
            Right
          </button>
        }
      >
        Placed to the right of the trigger.
      </Popover>
    </div>
  ),
};

export const DarkMode: StoryObj<PopoverProps> = {
  render: () => (
    <div className="dark rounded-xl bg-bg p-12">
      <Popover
        defaultOpen
        trigger={
          <button
            type="button"
            className="rounded-md border border-border bg-surface-elevated px-3 py-1.5 text-sm text-text"
          >
            Dark trigger
          </button>
        }
      >
        <p className="text-xs text-text-muted">Popover in dark mode.</p>
      </Popover>
    </div>
  ),
};

export const ThaiLongText: StoryObj<PopoverProps> = {
  render: () => (
    <div className="p-12">
      <Popover
        defaultOpen
        trigger={
          <button
            type="button"
            className="rounded-md border border-border bg-surface-elevated px-3 py-1.5 text-sm text-text"
          >
            ดูรายละเอียดเพิ่มเติม
          </button>
        }
      >
        <p className="break-words text-xs leading-relaxed text-text-muted">
          ข้อความอธิบายเพิ่มเติมภาษาไทยสำหรับแสดงผลในหน้าต่างป๊อปอัปซึ่งจะถูกจัดตำแหน่งให้อยู่ภายในขอบเขตหน้าจอโดยอัตโนมัติ
        </p>
      </Popover>
    </div>
  ),
};
