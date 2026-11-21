import type { ReactNode } from "react";
import { Chip, type ChipProps } from "./Chip";

type Meta<T> = {
  title: string;
  component: (props: T) => ReactNode;
  args?: Partial<T>;
};

type StoryObj<T> = {
  args?: Partial<T>;
  render?: (args: T) => ReactNode;
};

const meta: Meta<ChipProps> = {
  title: "Components/Chip",
  component: Chip,
  args: {
    children: "TypeScript",
  },
};

export default meta;

export const Default: StoryObj<ChipProps> = {};

export const VariantsAndStates: StoryObj<ChipProps> = {
  render: () => (
    <div className="flex flex-wrap gap-2">
      <Chip selectable defaultSelected>
        Selected
      </Chip>
      <Chip selectable>Unselected</Chip>
      <Chip removable onRemove={() => {}}>
        Removable
      </Chip>
      <Chip variant="outline" selectable removable>
        Outline Both
      </Chip>
      <Chip disabled selectable>
        Disabled
      </Chip>
    </div>
  ),
};

export const DarkMode: StoryObj<ChipProps> = {
  render: () => (
    <div className="dark bg-bg p-4 rounded-lg flex flex-wrap gap-2" data-theme="dark">
      <Chip selectable defaultSelected>
        Active Filter
      </Chip>
      <Chip removable onRemove={() => {}}>
        Tag: Release
      </Chip>
    </div>
  ),
};

export const ThaiLongText: StoryObj<ChipProps> = {
  args: {
    selectable: true,
    removable: true,
    children: "หมวดหมู่เอกสารสำคัญด้านการเงินและการบัญชีประจำปีงบประมาณ",
  },
};
