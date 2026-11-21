import type { ComponentType } from "react";
import { Copy, Edit, Trash2 } from "lucide-react";
import { Menu, type MenuItem, type MenuProps } from "./Menu";

interface Meta<T> {
  title: string;
  component: ComponentType<T>;
}

interface StoryObj<T> {
  args?: Partial<T>;
  render?: (args: T) => React.ReactNode;
}

const meta: Meta<MenuProps> = {
  title: "Components/Menu",
  component: Menu,
};

export default meta;

const SAMPLE_ITEMS: MenuItem[] = [
  { id: "edit", label: "Edit item", icon: <Edit className="h-3.5 w-3.5" />, shortcut: "E" },
  { id: "copy", label: "Duplicate", icon: <Copy className="h-3.5 w-3.5" />, shortcut: "⌘D" },
  {
    id: "delete",
    label: "Delete",
    icon: <Trash2 className="h-3.5 w-3.5" />,
    danger: true,
    separatorBefore: true,
  },
];

export const Default: StoryObj<MenuProps> = {
  render: () => (
    <div className="p-8">
      <Menu
        items={SAMPLE_ITEMS}
        trigger={
          <button
            type="button"
            className="rounded-md border border-border bg-surface-elevated px-3 py-1.5 text-sm font-medium text-text"
          >
            Actions
          </button>
        }
      />
    </div>
  ),
};

export const ContextMenuArea: StoryObj<MenuProps> = {
  render: () => (
    <Menu items={SAMPLE_ITEMS}>
      <div className="flex h-32 w-72 items-center justify-center rounded-lg border border-dashed border-border bg-surface text-xs text-text-muted">
        Right-click anywhere in this area
      </div>
    </Menu>
  ),
};

export const DarkMode: StoryObj<MenuProps> = {
  render: () => (
    <div className="dark rounded-xl bg-bg p-8 pb-36">
      <Menu
        defaultOpen
        items={SAMPLE_ITEMS}
        trigger={
          <button
            type="button"
            className="rounded-md border border-border bg-surface-elevated px-3 py-1.5 text-sm text-text"
          >
            Menu
          </button>
        }
      />
    </div>
  ),
};

export const ThaiLongText: StoryObj<MenuProps> = {
  render: () => (
    <div className="p-8 pb-40">
      <Menu
        defaultOpen
        items={[
          { id: "1", label: "แก้ไขรายละเอียดและสิทธิ์การเข้าถึงเอกสาร", shortcut: "E" },
          { id: "2", label: "ทำสำเนาไปยังพื้นที่ทำงานอื่นในองค์กร", shortcut: "⌘D" },
          { id: "3", label: "ลบรายการนี้ออกจากระบบถาวร", danger: true, separatorBefore: true },
        ]}
        trigger={
          <button
            type="button"
            className="rounded-md border border-border bg-surface-elevated px-3 py-1.5 text-sm text-text"
          >
            ตัวเลือกการจัดการ
          </button>
        }
      />
    </div>
  ),
};
