import type { ReactNode } from "react";
import { Breadcrumb, type BreadcrumbProps } from "./Breadcrumb";

type Meta<T> = {
  title: string;
  component: (props: T) => ReactNode;
  args?: Partial<T>;
};

type StoryObj<T> = {
  args?: Partial<T>;
  render?: (args: T) => ReactNode;
};

const meta: Meta<BreadcrumbProps> = {
  title: "Components/Breadcrumb",
  component: Breadcrumb,
  args: {
    items: [
      { label: "Home", href: "/" },
      { label: "Workspace", href: "/workspace" },
      { label: "Settings" },
    ],
  },
};

export default meta;

export const Default: StoryObj<BreadcrumbProps> = {};

export const CustomSeparator: StoryObj<BreadcrumbProps> = {
  args: {
    separator: <span className="text-text-muted">/</span>,
    items: [
      { label: "Dashboard", href: "/dashboard" },
      { label: "Projects", href: "/projects" },
      { label: "Analytics" },
    ],
  },
};

export const DarkMode: StoryObj<BreadcrumbProps> = {
  render: () => (
    <div className="dark bg-bg p-4 rounded-lg" data-theme="dark">
      <Breadcrumb
        items={[
          { label: "Home", href: "/" },
          { label: "Billing", href: "/billing" },
          { label: "Invoices" },
        ]}
      />
    </div>
  ),
};

export const ThaiLongText: StoryObj<BreadcrumbProps> = {
  args: {
    items: [
      { label: "หน้าหลักระบบบริหารจัดการองค์กร", href: "/" },
      { label: "การตั้งค่าความปลอดภัยและสิทธิ์การเข้าถึง", href: "/security" },
      { label: "รายละเอียดบันทึกการใช้งานของผู้ดูแลระบบประจำเดือน" },
    ],
  },
};
