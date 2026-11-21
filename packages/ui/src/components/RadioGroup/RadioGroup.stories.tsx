import { useState, type ComponentType } from "react";
import { RadioGroup, type RadioGroupProps } from "./RadioGroup";

interface Meta<T> {
  title: string;
  component: ComponentType<T>;
}

interface StoryObj<T> {
  args?: Partial<T>;
  render?: (args: T) => React.ReactNode;
}

const meta: Meta<RadioGroupProps> = {
  title: "Components/RadioGroup",
  component: RadioGroup,
};

export default meta;

const PLAN_OPTIONS = [
  { value: "starter", label: "Starter", description: "Up to 3 active workflows" },
  { value: "pro", label: "Pro", description: "Unlimited workflows and priority queue" },
  { value: "enterprise", label: "Enterprise", description: "Dedicated cluster", disabled: true },
];

export const Default: StoryObj<RadioGroupProps> = {
  render: () => {
    const [value, setValue] = useState("starter");
    return (
      <RadioGroup
        label="Select plan"
        value={value}
        onValueChange={setValue}
        options={PLAN_OPTIONS}
      />
    );
  },
};

export const Horizontal: StoryObj<RadioGroupProps> = {
  args: {
    label: "Deployment region",
    orientation: "horizontal",
    defaultValue: "ap-southeast-1",
    options: [
      { value: "us-east-1", label: "US East" },
      { value: "eu-west-1", label: "EU West" },
      { value: "ap-southeast-1", label: "Singapore" },
    ],
  },
};

export const DarkMode: StoryObj<RadioGroupProps> = {
  render: () => (
    <div className="dark rounded-xl bg-bg p-6">
      <RadioGroup label="Theme preference" defaultValue="pro" options={PLAN_OPTIONS} />
    </div>
  ),
};

export const ThaiLongText: StoryObj<RadioGroupProps> = {
  args: {
    label: "เลือกรูปแบบการประมวลผลและจัดเก็บข้อมูลสำหรับพื้นที่ทำงานของคุณ",
    defaultValue: "standard",
    options: [
      {
        value: "standard",
        label: "โหมดมาตรฐานสำหรับการใช้งานทั่วไปในองค์กร",
        description: "เหมาะสำหรับทีมขนาดเล็กถึงขนาดกลางที่ต้องการความสมดุลระหว่างความเร็วและค่าใช้จ่าย",
      },
      {
        value: "high",
        label: "โหมดประสิทธิภาพสูงสำหรับการประมวลผลข้อมูลขนาดใหญ่",
        description: "จัดสรรทรัพยากรเฉพาะทางพร้อมการสำรองข้อมูลอัตโนมัติในหลายภูมิภาค",
      },
    ],
  },
};
