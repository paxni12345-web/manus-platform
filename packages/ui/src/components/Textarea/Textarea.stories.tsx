import type { ComponentType, ReactNode } from "react";
import { Textarea, type TextareaProps } from "./Textarea";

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

const meta: Meta<TextareaProps> = {
  title: "Components/Textarea",
  component: Textarea,
};

export default meta;
type Story = StoryObj<TextareaProps>;

export const Default: Story = {
  args: {
    label: "Notes",
    placeholder: "Write a detailed note...",
    maxGraphemes: 200,
  },
};

export const States: Story = {
  render: () => (
    <div className="flex max-w-md flex-col gap-4">
      <Textarea label="Default" defaultValue="Short comment" maxGraphemes={100} />
      <Textarea
        label="Error state"
        defaultValue="Too long"
        maxGraphemes={5}
        error="Maximum character limit exceeded."
      />
      <Textarea label="Disabled" defaultValue="Read-only content" disabled />
    </div>
  ),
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
    label: "System prompt",
    defaultValue: "Summarize key findings.",
    maxGraphemes: 150,
  },
};

export const ThaiLongText: Story = {
  args: {
    label: "รายละเอียดเพิ่มเติม (นับตัวอักษรภาษาไทยแบบ Grapheme)",
    description: "สระบน สระล่าง และวรรณยุกต์จะไม่ถูกนับเกินจำนวนจริง เช่น คำว่า น้ำ = 2 ตัวอักษร",
    defaultValue:
      "รายงานสรุปผลการดำเนินงานประจำปีงบประมาณนี้แสดงให้เห็นถึงพัฒนาการด้านความแม่นยำและความเสถียรของระบบอย่างต่อเนื่อง",
    maxGraphemes: 250,
  },
};
