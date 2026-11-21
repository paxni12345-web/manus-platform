import type { ComponentType, ReactNode } from "react";
import { VirtualList, type VirtualListProps } from "./VirtualList";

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

interface SampleItem {
  id: number;
  title: string;
  tall: boolean;
}

const sampleItems: SampleItem[] = Array.from({ length: 5000 }, (_, i) => ({
  id: i,
  title: `Log entry #${i + 1}`,
  tall: i % 3 === 0,
}));

const meta: Meta<VirtualListProps<SampleItem>> = {
  title: "Components/VirtualList",
  component: VirtualList,
};

export default meta;
type Story = StoryObj<VirtualListProps<SampleItem>>;

export const Default: Story = {
  args: {
    items: sampleItems,
    height: 320,
    estimateSize: (i) => (i % 3 === 0 ? 72 : 44),
    renderItem: (item) => (
      <div className="border-b border-border px-4 py-2 text-sm text-text">
        <div className="font-medium">{item.title}</div>
        {item.tall ? <div className="text-xs text-text-muted">Extended metadata row</div> : null}
      </div>
    ),
  },
};

export const Compact: Story = {
  args: {
    items: sampleItems.slice(0, 100),
    height: 240,
    estimateSize: () => 36,
    renderItem: (item) => <div className="border-b border-border px-3 py-1.5 text-xs">{item.title}</div>,
  },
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
    items: sampleItems.slice(0, 200),
    height: 280,
    estimateSize: (i) => (i % 2 === 0 ? 56 : 40),
    renderItem: (item) => <div className="border-b border-border px-4 py-2 text-sm">{item.title}</div>,
  },
};

export const ThaiLongText: Story = {
  args: {
    items: Array.from({ length: 1000 }, (_, i) => ({
      id: i,
      title: `รายการบันทึกเหตุการณ์ระบบลำดับที่ ${i + 1}: การประมวลผลข้อมูลและตรวจสอบความถูกต้องเสร็จสมบูรณ์`,
      tall: false,
    })),
    height: 300,
    estimateSize: () => 56,
    renderItem: (item) => <div className="border-b border-border px-4 py-3 text-sm">{item.title}</div>,
  },
};
