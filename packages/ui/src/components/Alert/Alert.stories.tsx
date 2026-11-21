import type { ComponentType, ReactNode } from "react";
import { Alert, type AlertProps } from "./Alert";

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

const meta: Meta<AlertProps> = {
  title: "Components/Alert",
  component: Alert,
};

export default meta;

export const Default: StoryObj<AlertProps> = {
  args: {
    variant: "info",
    title: "System update available",
    children: "A new platform version is ready to install.",
  },
};

export const VariantsAndStates: StoryObj<AlertProps> = {
  render: () => (
    <div className="flex flex-col gap-3 max-w-lg">
      <Alert variant="info" title="Information">
        Your workspace is synced.
      </Alert>
      <Alert variant="success" title="Success">
        Deployment completed without errors.
      </Alert>
      <Alert variant="warning" title="Warning" dismissible>
        API quota is at 85% capacity.
      </Alert>
      <Alert variant="danger" title="Error">
        Unable to connect to the database cluster.
      </Alert>
    </div>
  ),
};

export const DarkMode: StoryObj<AlertProps> = {
  decorators: [
    (Story) => (
      <div className="dark bg-bg p-6 text-text rounded-lg">
        <Story />
      </div>
    ),
  ],
  render: () => (
    <div className="flex flex-col gap-3 max-w-lg">
      <Alert variant="info" title="Dark Info">
        Background tokens adapt automatically.
      </Alert>
      <Alert variant="danger" title="Dark Danger">
        Critical failure detected.
      </Alert>
    </div>
  ),
};

export const ThaiLongText: StoryObj<AlertProps> = {
  args: {
    variant: "warning",
    title: "แจ้งเตือนการใช้งานทรัพยากรใกล้ถึงขีดจำกัดที่กำหนดไว้",
    children:
      "ระบบตรวจพบว่าปริมาณการใช้งานหน่วยความจำและการประมวลผลของเวิร์กสเปซเกินร้อยละ 85 กรุณาตรวจสอบและปรับขนาดทรัพยากร",
    dismissible: true,
  },
};
