import type { ComponentType, ReactNode } from "react";
import { TreeView, type TreeNode, type TreeViewProps } from "./TreeView";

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

const sampleTree: TreeNode[] = [
  {
    id: "src",
    label: "src",
    children: [
      {
        id: "components",
        label: "components",
        children: [
          { id: "button", label: "Button.tsx" },
          { id: "tree", label: "TreeView.tsx" },
        ],
      },
      { id: "index", label: "index.ts" },
    ],
  },
  { id: "pkg", label: "package.json" },
];

const meta: Meta<TreeViewProps> = {
  title: "Components/TreeView",
  component: TreeView,
};

export default meta;
type Story = StoryObj<TreeViewProps>;

export const Default: Story = {
  args: {
    items: sampleTree,
    defaultExpandedIds: ["src"],
    defaultSelectedId: "index",
  },
};

export const AllCollapsed: Story = {
  args: {
    items: sampleTree,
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
    items: sampleTree,
    defaultExpandedIds: ["src", "components"],
    defaultSelectedId: "tree",
  },
};

export const ThaiLongText: Story = {
  args: {
    items: [
      {
        id: "root",
        label: "คลังเอกสารโครงการพัฒนาระบบสารสนเทศประจำปี",
        children: [
          { id: "doc1", label: "ข้อกำหนดความต้องการทางธุรกิจและแผนการดำเนินงาน.pdf" },
          { id: "doc2", label: "รายงานผลการทดสอบประสิทธิภาพและความปลอดภัย.xlsx" },
        ],
      },
    ],
    defaultExpandedIds: ["root"],
  },
};
