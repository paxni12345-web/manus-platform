import type { ReactNode } from "react";
import { Badge, type BadgeProps } from "./Badge";

type Meta<T> = {
  title: string;
  component: (props: T) => ReactNode;
  args?: Partial<T>;
};

type StoryObj<T> = {
  args?: Partial<T>;
  render?: (args: T) => ReactNode;
};

const meta: Meta<BadgeProps> = {
  title: "Components/Badge",
  component: Badge,
  args: {
    children: "Active",
    variant: "success",
  },
};

export default meta;

export const Default: StoryObj<BadgeProps> = {};

export const Variants: StoryObj<BadgeProps> = {
  render: () => (
    <div className="flex flex-wrap gap-2">
      <Badge variant="neutral">Neutral</Badge>
      <Badge variant="info">Info</Badge>
      <Badge variant="success">Success</Badge>
      <Badge variant="warning">Warning</Badge>
      <Badge variant="danger">Danger</Badge>
    </div>
  ),
};

export const DarkMode: StoryObj<BadgeProps> = {
  render: () => (
    <div className="dark bg-bg p-4 rounded-lg flex flex-wrap gap-2" data-theme="dark">
      <Badge variant="info">Processing</Badge>
      <Badge variant="success">Verified</Badge>
      <Badge variant="warning">Pending</Badge>
      <Badge variant="danger">Failed</Badge>
    </div>
  ),
};

export const ThaiLongText: StoryObj<BadgeProps> = {
  args: {
    variant: "info",
    children: "กำลังดำเนินการตรวจสอบเอกสารและข้อมูลประจำตัวผู้ใช้งานระบบ",
  },
};
