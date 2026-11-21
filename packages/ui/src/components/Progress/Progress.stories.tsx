import type { ComponentType } from "react";
import { Progress, type ProgressProps } from "./Progress";

interface Meta<T> {
  title: string;
  component: ComponentType<T>;
}

interface StoryObj<T> {
  args?: Partial<T>;
  render?: (args: T) => React.ReactNode;
}

const meta: Meta<ProgressProps> = {
  title: "Components/Progress",
  component: Progress,
};

export default meta;

export const Default: StoryObj<ProgressProps> = {
  args: {
    value: 64,
    label: "Uploading assets",
    showValue: true,
  },
};

export const VariantsAndStates: StoryObj<ProgressProps> = {
  render: () => (
    <div className="max-w-md space-y-4">
      <Progress value={85} tone="success" label="Completed" showValue />
      <Progress value={45} tone="warning" size="lg" label="Syncing" showValue />
      <Progress indeterminate label="Processing..." />
      <div className="flex items-center gap-6 pt-2">
        <Progress variant="circular" value={72} showValue label="Build" />
        <Progress variant="circular" indeterminate tone="primary" label="Running" />
      </div>
    </div>
  ),
};

export const DarkMode: StoryObj<ProgressProps> = {
  render: () => (
    <div className="dark max-w-md space-y-4 rounded-xl bg-bg p-6">
      <Progress value={70} label="Dark progress bar" showValue />
      <Progress variant="circular" value={90} tone="success" showValue label="Ready" />
    </div>
  ),
};

export const ThaiLongText: StoryObj<ProgressProps> = {
  args: {
    value: 52,
    showValue: true,
    label: "กำลังอัปโหลดเอกสารและประมวลผลข้อมูลขนาดใหญ่สำหรับโครงการของคุณ กรุณารอสักครู่",
  },
};
