import { useState, type ComponentType } from "react";
import { Drawer, type DrawerProps } from "./Drawer";

interface Meta<T> {
  title: string;
  component: ComponentType<T>;
}

interface StoryObj<T> {
  args?: Partial<T>;
  render?: (args: T) => React.ReactNode;
}

const meta: Meta<DrawerProps> = {
  title: "Components/Drawer",
  component: Drawer,
};

export default meta;

export const Default: StoryObj<DrawerProps> = {
  render: () => {
    const [open, setOpen] = useState(false);
    return (
      <div>
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="rounded-md bg-primary px-3 py-1.5 text-sm font-medium text-primary-foreground"
        >
          Open drawer
        </button>
        <Drawer
          open={open}
          onOpenChange={setOpen}
          title="Workspace settings"
          description="Configure defaults and member permissions."
        >
          <p className="text-sm text-text-muted">Drawer body content goes here.</p>
        </Drawer>
      </div>
    );
  },
};

export const BottomSheet: StoryObj<DrawerProps> = {
  args: {
    open: true,
    side: "bottom",
    title: "Filter options",
    children: <p className="text-sm text-text-muted">Swipe down or press Esc to close.</p>,
  },
};

export const DarkMode: StoryObj<DrawerProps> = {
  render: () => (
    <div className="dark">
      <Drawer open side="right" title="Dark drawer" description="Dark theme tokens">
        <p className="text-sm text-text-muted">Content inside dark drawer.</p>
      </Drawer>
    </div>
  ),
};

export const ThaiLongText: StoryObj<DrawerProps> = {
  args: {
    open: true,
    side: "right",
    title: "การตั้งค่าพื้นที่ทำงานและสิทธิ์การเข้าถึงสำหรับสมาชิกในองค์กร",
    description: "จัดการการเชื่อมต่อบริการภายนอกและการแจ้งเตือนแบบเรียลไทม์",
    children: (
      <p className="text-sm leading-relaxed text-text-muted">
        เนื้อหาภายในลิ้นชักสามารถรองรับข้อความภาษาไทยที่มีความยาวมากได้อย่างเหมาะสมและเลื่อนดูได้สะดวก
      </p>
    ),
  },
};
