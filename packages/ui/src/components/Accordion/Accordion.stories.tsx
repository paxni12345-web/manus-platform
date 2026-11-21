import type { ComponentType, ReactNode } from "react";
import { Accordion, type AccordionItem, type AccordionProps } from "./Accordion";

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

const sampleItems: AccordionItem[] = [
  {
    id: "overview",
    title: "What is Manus Platform?",
    content: "An accessible multi-agent workspace and execution platform.",
  },
  {
    id: "security",
    title: "How is workspace data isolated?",
    content: "Each tenant runs in an isolated sandbox with strict RBAC.",
  },
  {
    id: "disabled",
    title: "Enterprise SLA (Coming soon)",
    content: "Details will be published soon.",
    disabled: true,
  },
];

const meta: Meta<AccordionProps> = {
  title: "Components/Accordion",
  component: Accordion,
};

export default meta;

export const Default: StoryObj<AccordionProps> = {
  args: {
    items: sampleItems,
    defaultValue: ["overview"],
  },
};

export const VariantsAndStates: StoryObj<AccordionProps> = {
  render: () => (
    <div className="max-w-lg space-y-4">
      <Accordion type="multiple" defaultValue={["overview", "security"]} items={sampleItems} />
    </div>
  ),
};

export const DarkMode: StoryObj<AccordionProps> = {
  decorators: [
    (Story) => (
      <div className="dark bg-bg p-6 text-text rounded-lg">
        <Story />
      </div>
    ),
  ],
  render: () => (
    <div className="max-w-lg">
      <Accordion items={sampleItems} defaultValue={["overview"]} />
    </div>
  ),
};

export const ThaiLongText: StoryObj<AccordionProps> = {
  args: {
    defaultValue: ["th-1"],
    items: [
      {
        id: "th-1",
        title: "วิธีการตั้งค่าการเชื่อมต่อฐานข้อมูลและการสำรองข้อมูลอัตโนมัติสำหรับองค์กรขนาดใหญ่",
        content:
          "คุณสามารถกำหนดตารางเวลาการสำรองข้อมูลอัตโนมัติได้จากหน้าการตั้งค่าเวิร์กสเปซ โดยระบบจะเข้ารหัสข้อมูลทั้งหมดก่อนจัดเก็บ",
      },
      {
        id: "th-2",
        title: "นโยบายการเก็บรักษาบันทึกการใช้งานและประวัติการสนทนา",
        content: "บันทึกการใช้งานจะถูกจัดเก็บอย่างปลอดภัยตามระยะเวลาที่ผู้ดูแลระบบกำหนด",
      },
    ],
  },
};
