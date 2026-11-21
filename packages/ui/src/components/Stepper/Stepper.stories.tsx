import type { ComponentType, ReactNode } from "react";
import { Stepper, type StepItem, type StepperProps } from "./Stepper";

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

const sampleSteps: StepItem[] = [
  { id: "account", title: "Account", description: "Create credentials", content: "Step 1: Account setup" },
  { id: "profile", title: "Profile", description: "Personal details", content: "Step 2: Profile info" },
  { id: "review", title: "Review", description: "Confirm & submit", content: "Step 3: Review all fields" },
];

const meta: Meta<StepperProps> = {
  title: "Components/Stepper",
  component: Stepper,
};

export default meta;
type Story = StoryObj<StepperProps>;

export const Default: Story = {
  args: {
    steps: sampleSteps,
    defaultStep: 0,
  },
};

export const MiddleStepClickable: Story = {
  args: {
    steps: sampleSteps,
    defaultStep: 1,
    allowStepClick: true,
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
    steps: sampleSteps,
    defaultStep: 1,
  },
};

export const ThaiLongText: Story = {
  args: {
    steps: [
      {
        id: "1",
        title: "ข้อมูลผู้ยื่นคำร้อง",
        description: "กรอกชื่อ-นามสกุลและข้อมูลติดต่อ",
        content: "ขั้นตอนที่ 1: ตรวจสอบข้อมูลพื้นฐานของผู้ใช้งานในระบบ",
      },
      {
        id: "2",
        title: "แนบเอกสารประกอบ",
        description: "อัปโหลดไฟล์ PDF หรือรูปภาพ",
        content: "ขั้นตอนที่ 2: อัปโหลดเอกสารยืนยันตัวตน",
      },
      {
        id: "3",
        title: "ยืนยันและส่งคำร้อง",
        description: "ตรวจสอบความถูกต้องก่อนบันทึก",
        content: "ขั้นตอนที่ 3: ยืนยันการส่งคำร้องเข้าสู่ระบบ",
      },
    ],
    prevLabel: "ย้อนกลับ",
    nextLabel: "ถัดไป",
    completeLabel: "เสร็จสิ้น",
  },
};
