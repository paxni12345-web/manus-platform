import type { ComponentType, ReactNode } from "react";
import { Slider, type SliderProps } from "./Slider";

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

const meta: Meta<SliderProps> = {
  title: "Components/Slider",
  component: Slider,
};

export default meta;
type Story = StoryObj<SliderProps>;

export const Default: Story = {
  args: {
    label: "Volume",
    defaultValue: 40,
  },
};

export const Variants: Story = {
  render: () => (
    <div className="flex max-w-md flex-col gap-6">
      <Slider label="Single value" defaultValue={65} />
      <Slider label="Price range" defaultValue={[20, 80]} min={0} max={100} step={5} />
      <Slider label="Disabled" defaultValue={50} disabled />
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
    label: "Threshold range",
    defaultValue: [25, 75],
  },
};

export const ThaiLongText: Story = {
  args: {
    label: "ช่วงคะแนนความพึงพอใจขั้นต่ำและขั้นสูงสุดสำหรับการคัดกรองข้อมูล",
    defaultValue: [30, 85],
    min: 0,
    max: 100,
  },
};
