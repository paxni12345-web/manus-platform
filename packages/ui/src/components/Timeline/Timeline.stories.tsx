import type { ComponentType, ReactNode } from "react";
import { Timeline, type TimelineItem, type TimelineProps } from "./Timeline";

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

const sampleItems: TimelineItem[] = [
  {
    id: "1",
    title: "Build started",
    timestamp: "2026-11-21T09:00:00Z",
    displayTime: "09:00 UTC",
    description: "Triggered CI pipeline for release v1.4.0.",
    status: "info",
  },
  {
    id: "2",
    title: "Tests passed",
    timestamp: "2026-11-21T09:04:00Z",
    displayTime: "09:04 UTC",
    description: "All 142 unit and accessibility checks succeeded.",
    status: "success",
  },
  {
    id: "3",
    title: "Deployment warning",
    timestamp: "2026-11-21T09:08:00Z",
    displayTime: "09:08 UTC",
    description: "Edge cache warm-up took longer than expected.",
    status: "warning",
  },
];

const meta: Meta<TimelineProps> = {
  title: "Components/Timeline",
  component: Timeline,
};

export default meta;
type Story = StoryObj<TimelineProps>;

export const Default: Story = {
  args: {
    items: sampleItems,
    order: "asc",
  },
};

export const Descending: Story = {
  args: {
    items: sampleItems,
    order: "desc",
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
    items: sampleItems,
  },
};

export const ThaiLongText: Story = {
  args: {
    items: [
      {
        id: "t1",
        title: "เริ่มต้นการตรวจสอบคำร้องและเอกสารประกอบ",
        timestamp: "2026-11-21T10:00:00Z",
        displayTime: "10:00 น.",
        description: "เจ้าหน้าที่รับเรื่องและตรวจสอบความครบถ้วนของเอกสารเบื้องต้นเรียบร้อยแล้ว",
        status: "info",
      },
      {
        id: "t2",
        title: "อนุมัติคำร้องและส่งต่อให้ฝ่ายปฏิบัติการ",
        timestamp: "2026-11-21T11:30:00Z",
        displayTime: "11:30 น.",
        description: "ระบบบันทึกผลการอนุมัติและแจ้งเตือนผู้เกี่ยวข้องผ่านช่องทางที่กำหนด",
        status: "success",
      },
    ],
  },
};
