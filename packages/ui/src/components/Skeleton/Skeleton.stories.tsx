import type { ComponentType, ReactNode } from "react";
import { Skeleton, type SkeletonProps } from "./Skeleton";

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

const meta: Meta<SkeletonProps> = {
  title: "Components/Skeleton",
  component: Skeleton,
};

export default meta;

export const Default: StoryObj<SkeletonProps> = {
  args: {
    variant: "rectangular",
    width: 240,
    height: 24,
  },
};

export const VariantsAndStates: StoryObj<SkeletonProps> = {
  render: () => (
    <div className="flex flex-col gap-4 max-w-sm">
      <div className="flex items-center gap-3">
        <Skeleton variant="circular" width={40} height={40} />
        <div className="flex-1">
          <Skeleton variant="text" lines={2} />
        </div>
      </div>
      <Skeleton variant="rectangular" height={96} aria-label="Loading card" />
    </div>
  ),
};

export const DarkMode: StoryObj<SkeletonProps> = {
  decorators: [
    (Story) => (
      <div className="dark bg-bg p-6 text-text rounded-lg">
        <Story />
      </div>
    ),
  ],
  render: () => (
    <div className="space-y-3 max-w-xs">
      <Skeleton variant="text" lines={3} />
    </div>
  ),
};

export const ThaiLongText: StoryObj<SkeletonProps> = {
  render: () => (
    <div className="space-y-2 max-w-md">
      <p className="text-sm text-text-muted">
        กำลังโหลดข้อมูลสรุปผลการวิเคราะห์และเอกสารประกอบการประชุมประจำไตรมาส...
      </p>
      <Skeleton
        variant="text"
        lines={3}
        aria-label="กำลังโหลดข้อมูลสรุปผลการวิเคราะห์และเอกสารประกอบการประชุม"
      />
    </div>
  ),
};
