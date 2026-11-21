import type { ReactNode } from "react";
import { CommandPalette, type CommandPaletteProps } from "./CommandPalette";

type Meta<T> = {
  title: string;
  component: (props: T) => ReactNode;
  args?: Partial<T>;
};

type StoryObj<T> = {
  args?: Partial<T>;
  render?: (args: T) => ReactNode;
};

const SAMPLE_ITEMS = [
  { id: "new-doc", label: "Create new document", group: "File", shortcut: "⌘N" },
  { id: "search", label: "Search workspace", group: "Navigation", shortcut: "⌘P" },
  { id: "theme", label: "Toggle dark mode", group: "Preferences", shortcut: "⌘T" },
];

const meta: Meta<CommandPaletteProps> = {
  title: "Components/CommandPalette",
  component: CommandPalette,
  args: {
    items: SAMPLE_ITEMS,
    defaultOpen: true,
  },
};

export default meta;

export const Default: StoryObj<CommandPaletteProps> = {};

export const DarkMode: StoryObj<CommandPaletteProps> = {
  render: () => (
    <div className="dark bg-bg min-h-80 p-4 rounded-lg" data-theme="dark">
      <CommandPalette items={SAMPLE_ITEMS} defaultOpen />
    </div>
  ),
};

export const ThaiLongText: StoryObj<CommandPaletteProps> = {
  args: {
    defaultOpen: true,
    placeholder: "พิมพ์คำสั่งที่ต้องการค้นหาในระบบบริหารจัดการองค์กร...",
    items: [
      {
        id: "1",
        label: "สร้างรายงานสรุปผลการดำเนินงานประจำไตรมาสและส่งออกเป็น PDF",
        group: "รายงาน",
      },
      {
        id: "2",
        label: "จัดการสิทธิ์การเข้าถึงข้อมูลและตรวจสอบบันทึกความปลอดภัย",
        group: "ผู้ดูแลระบบ",
      },
    ],
  },
};
