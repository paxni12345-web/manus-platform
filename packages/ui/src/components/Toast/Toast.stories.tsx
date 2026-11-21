import type { ComponentType, ReactNode } from "react";
import { ToastProvider, useToast, type ToastProviderProps } from "./Toast";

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

const meta: Meta<ToastProviderProps> = {
  title: "Components/Toast",
  component: ToastProvider,
};

export default meta;

function ToastTriggerDemo({ thai = false }: { thai?: boolean }) {
  const { toast } = useToast();
  return (
    <div className="flex flex-wrap gap-2">
      <button
        type="button"
        onClick={() =>
          toast({
            variant: "success",
            title: thai ? "บันทึกการเปลี่ยนแปลงเรียบร้อยแล้ว" : "Changes saved",
            description: thai
              ? "ระบบได้อัปเดตข้อมูลการตั้งค่าเวิร์กสเปซของคุณเรียบร้อยแล้ว"
              : "Your workspace preferences have been updated.",
          })
        }
        className="rounded-md border border-border px-3 py-1.5 text-sm"
      >
        Show Success
      </button>
      <button
        type="button"
        onClick={() =>
          toast({
            variant: "danger",
            title: thai ? "เกิดข้อผิดพลาดในการเชื่อมต่อเซิร์ฟเวอร์" : "Connection failed",
          })
        }
        className="rounded-md border border-border px-3 py-1.5 text-sm"
      >
        Show Error
      </button>
    </div>
  );
}

export const Default: StoryObj<ToastProviderProps> = {
  render: () => (
    <ToastProvider>
      <ToastTriggerDemo />
    </ToastProvider>
  ),
};

export const VariantsAndStates: StoryObj<ToastProviderProps> = {
  render: () => (
    <ToastProvider maxVisible={3}>
      <ToastTriggerDemo />
    </ToastProvider>
  ),
};

export const DarkMode: StoryObj<ToastProviderProps> = {
  decorators: [
    (Story) => (
      <div className="dark bg-bg p-6 text-text rounded-lg min-h-[160px]">
        <Story />
      </div>
    ),
  ],
  render: () => (
    <ToastProvider>
      <ToastTriggerDemo />
    </ToastProvider>
  ),
};

export const ThaiLongText: StoryObj<ToastProviderProps> = {
  render: () => (
    <ToastProvider>
      <ToastTriggerDemo thai />
    </ToastProvider>
  ),
};
