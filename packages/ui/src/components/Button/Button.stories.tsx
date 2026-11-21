import type { ComponentType, ReactNode } from "react";
import { Sparkles } from "lucide-react";
import { Button, type ButtonProps } from "./Button";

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

const meta: Meta<ButtonProps> = {
  title: "Components/Button",
  component: Button,
};

export default meta;

export const Default: StoryObj<ButtonProps> = {
  args: {
    children: "Save changes",
    variant: "primary",
    size: "md",
  },
};

export const VariantsAndStates: StoryObj<ButtonProps> = {
  render: () => (
    <div className="flex flex-wrap items-center gap-3">
      <Button variant="primary">Primary</Button>
      <Button variant="secondary">Secondary</Button>
      <Button variant="ghost">Ghost</Button>
      <Button variant="danger">Danger</Button>
      <Button size="sm">Small</Button>
      <Button size="lg" icon={<Sparkles className="h-4 w-4" />}>
        With Icon
      </Button>
      <Button loading>Loading</Button>
      <Button disabled>Disabled</Button>
      <Button asChild variant="secondary">
        <a href="#action">As Link</a>
      </Button>
    </div>
  ),
};

export const DarkMode: StoryObj<ButtonProps> = {
  decorators: [
    (Story) => (
      <div className="dark bg-bg p-6 text-text rounded-lg">
        <Story />
      </div>
    ),
  ],
  render: () => (
    <div className="flex flex-wrap gap-3">
      <Button variant="primary">Primary Dark</Button>
      <Button variant="secondary">Secondary Dark</Button>
      <Button variant="danger">Danger Dark</Button>
    </div>
  ),
};

export const ThaiLongText: StoryObj<ButtonProps> = {
  args: {
    variant: "primary",
    children: "บันทึกการตั้งค่าและดำเนินการสร้างรายงานวิเคราะห์ข้อมูลอัตโนมัติทันที",
  },
};
