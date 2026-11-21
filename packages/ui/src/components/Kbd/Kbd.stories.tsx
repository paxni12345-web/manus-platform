import type { ComponentType } from "react";
import { Kbd, type KbdProps } from "./Kbd";

interface Meta<T> {
  title: string;
  component: ComponentType<T>;
}

interface StoryObj<T> {
  args?: Partial<T>;
  render?: (args: T) => React.ReactNode;
}

const meta: Meta<KbdProps> = {
  title: "Components/Kbd",
  component: Kbd,
};

export default meta;

export const Default: StoryObj<KbdProps> = {
  args: {
    keys: ["⌘", "K"],
  },
};

export const VariantsAndSizes: StoryObj<KbdProps> = {
  render: () => (
    <div className="flex flex-wrap items-center gap-4 text-sm text-text">
      <Kbd size="sm">Esc</Kbd>
      <Kbd size="md" keys={["Ctrl", "Shift", "P"]} />
      <Kbd variant="outline" keys={["Alt", "Enter"]} />
    </div>
  ),
};

export const DarkMode: StoryObj<KbdProps> = {
  render: () => (
    <div className="dark flex items-center gap-3 rounded-lg bg-bg p-4 text-text">
      <span className="text-sm">Open command palette</span>
      <Kbd keys={["⌘", "K"]} />
    </div>
  ),
};

export const ThaiLongText: StoryObj<KbdProps> = {
  render: () => (
    <div className="flex flex-wrap items-center gap-2 text-sm text-text">
      <span>กดปุ่มลัดเพื่อค้นหาคำสั่งหรือเอกสารอย่างรวดเร็ว:</span>
      <Kbd keys={["Ctrl", "Shift", "Space"]} />
    </div>
  ),
};
