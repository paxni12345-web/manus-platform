import type { ComponentType, ReactNode } from "react";
import { Avatar, type AvatarProps } from "./Avatar";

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

const meta: Meta<AvatarProps> = {
  title: "Components/Avatar",
  component: Avatar,
};

export default meta;

export const Default: StoryObj<AvatarProps> = {
  args: {
    name: "Jane Doe",
    size: "md",
  },
};

export const VariantsAndStates: StoryObj<AvatarProps> = {
  render: () => (
    <div className="flex items-center gap-4">
      <Avatar size="xs" name="Alice" />
      <Avatar size="sm" name="Bob Smith" status="online" />
      <Avatar size="md" src="https://example.com/broken.png" name="Carol White" status="away" />
      <Avatar size="lg" name="Dan Lee" status="busy" />
      <Avatar size="xl" />
    </div>
  ),
};

export const DarkMode: StoryObj<AvatarProps> = {
  decorators: [
    (Story) => (
      <div className="dark bg-bg p-6 text-text rounded-lg">
        <Story />
      </div>
    ),
  ],
  render: () => (
    <div className="flex items-center gap-3">
      <Avatar name="Manus Agent" status="online" />
      <Avatar name="System Admin" status="offline" />
    </div>
  ),
};

export const ThaiLongText: StoryObj<AvatarProps> = {
  render: () => (
    <div className="flex items-center gap-3">
      <Avatar name="สมชาย ใจดี" size="lg" status="online" />
      <Avatar name="กนกพร รัตนากรณ์พิทักษ์สกุล" size="md" />
    </div>
  ),
};
