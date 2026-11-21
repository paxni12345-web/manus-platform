import type { ReactNode } from "react";
import { Checkbox, type CheckboxProps } from "./Checkbox";

type Meta<T> = {
  title: string;
  component: (props: T) => ReactNode;
  args?: Partial<T>;
};

type StoryObj<T> = {
  args?: Partial<T>;
  render?: (args: T) => ReactNode;
};

const meta: Meta<CheckboxProps> = {
  title: "Components/Checkbox",
  component: Checkbox,
  args: {
    label: "Accept terms and conditions",
  },
};

export default meta;

export const Default: StoryObj<CheckboxProps> = {};

export const States: StoryObj<CheckboxProps> = {
  render: () => (
    <div className="flex flex-col gap-3">
      <Checkbox label="Unchecked" defaultChecked={false} />
      <Checkbox label="Checked" defaultChecked />
      <Checkbox label="Indeterminate" indeterminate />
      <Checkbox label="Disabled" disabled defaultChecked />
      <Checkbox label="With error" error="This field is required" />
    </div>
  ),
};

export const DarkMode: StoryObj<CheckboxProps> = {
  render: () => (
    <div className="dark bg-bg p-4 rounded-lg flex flex-col gap-2" data-theme="dark">
      <Checkbox label="Enable notifications" defaultChecked />
      <Checkbox label="Partial selection" indeterminate />
    </div>
  ),
};

export const ThaiLongText: StoryObj<CheckboxProps> = {
  args: {
    label: "ข้าพเจ้ายินยอมให้ระบบจัดเก็บและประมวลผลข้อมูลส่วนบุคคลตามนโยบายความเป็นส่วนตัวขององค์กร",
    description: "สามารถเปลี่ยนแปลงการตั้งค่าความยินยอมได้ตลอดเวลาในหน้าการตั้งค่าบัญชีผู้ใช้งาน",
  },
};
