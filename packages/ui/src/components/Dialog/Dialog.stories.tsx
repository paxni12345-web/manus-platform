import { useState, type ComponentType, type ReactNode } from "react";
import { Dialog, type DialogProps } from "./Dialog";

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

const meta: Meta<DialogProps> = {
  title: "Components/Dialog",
  component: Dialog,
};

export default meta;

function DialogDemo({ title, description }: { title: string; description: string }) {
  const [open, setOpen] = useState(true);
  return (
    <div>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="rounded-md border border-border px-3 py-1.5 text-sm"
      >
        Open Dialog
      </button>
      <Dialog
        open={open}
        onClose={() => setOpen(false)}
        title={title}
        description={description}
        footer={
          <button
            type="button"
            onClick={() => setOpen(false)}
            className="rounded-md bg-primary px-3 py-1.5 text-sm text-primary-foreground"
          >
            Confirm
          </button>
        }
      >
        Dialog body content goes here.
      </Dialog>
    </div>
  );
}

export const Default: StoryObj<DialogProps> = {
  render: () => (
    <DialogDemo title="Confirm Action" description="Are you sure you want to proceed?" />
  ),
};

export const VariantsAndStates: StoryObj<DialogProps> = {
  render: () => (
    <Dialog
      open
      onClose={() => {}}
      title="Delete Workspace"
      description="This action cannot be undone."
      footer={
        <>
          <button type="button" className="rounded-md border border-border px-3 py-1.5 text-sm">
            Cancel
          </button>
          <button
            type="button"
            className="rounded-md bg-danger px-3 py-1.5 text-sm text-danger-foreground"
          >
            Delete
          </button>
        </>
      }
    >
      All active runs and logs will be permanently removed.
    </Dialog>
  ),
};

export const DarkMode: StoryObj<DialogProps> = {
  decorators: [
    (Story) => (
      <div className="dark bg-bg p-6 text-text rounded-lg min-h-[280px]">
        <Story />
      </div>
    ),
  ],
  render: () => (
    <Dialog open onClose={() => {}} title="Dark Mode Dialog" description="Accessible modal">
      Content inside dark surface.
    </Dialog>
  ),
};

export const ThaiLongText: StoryObj<DialogProps> = {
  render: () => (
    <Dialog
      open
      onClose={() => {}}
      title="ยืนยันการบันทึกการเปลี่ยนแปลงการตั้งค่าระบบและสิทธิ์การเข้าถึง"
      description="กรุณาตรวจสอบรายละเอียดทั้งหมดก่อนดำเนินการยืนยันการเปลี่ยนแปลงในเวิร์กสเปซนี้"
    >
      การดำเนินการนี้จะมีผลทันทีกับสมาชิกทุกคนในทีมและไม่สามารถย้อนกลับได้อัตโนมัติ
    </Dialog>
  ),
};
