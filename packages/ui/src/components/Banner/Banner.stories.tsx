import type { ReactNode } from "react";
import { Banner, type BannerProps } from "./Banner";

type Meta<T> = {
  title: string;
  component: (props: T) => ReactNode;
  args?: Partial<T>;
};

type StoryObj<T> = {
  args?: Partial<T>;
  render?: (args: T) => ReactNode;
};

const meta: Meta<BannerProps> = {
  title: "Components/Banner",
  component: Banner,
  args: {
    variant: "info",
    title: "System update",
    children: "Scheduled maintenance will begin at 02:00 UTC.",
  },
};

export default meta;

export const Default: StoryObj<BannerProps> = {};

export const Variants: StoryObj<BannerProps> = {
  render: () => (
    <div className="flex flex-col gap-3">
      <Banner variant="info" title="Information">
        New API version is now available.
      </Banner>
      <Banner variant="success" title="Completed">
        Workspace migration finished successfully.
      </Banner>
      <Banner variant="warning" title="Warning">
        Your API quota is at 85% capacity.
      </Banner>
      <Banner variant="danger" title="Critical">
        Payment method expired. Update billing details to avoid interruption.
      </Banner>
    </div>
  ),
};

export const DarkMode: StoryObj<BannerProps> = {
  render: () => (
    <div className="dark bg-bg p-4 rounded-lg" data-theme="dark">
      <Banner variant="warning" title="Dark Mode Notice">
        Session will expire in 5 minutes.
      </Banner>
    </div>
  ),
};

export const ThaiLongText: StoryObj<BannerProps> = {
  args: {
    variant: "warning",
    title: "ประกาศแจ้งเตือนการปรับปรุงระบบชั่วคราว",
    children:
      "ระบบจะทำการปิดปรับปรุงเพื่อเพิ่มประสิทธิภาพการทำงานของฐานข้อมูลและเครือข่ายในวันอาทิตย์นี้ เวลา 02:00 น. ถึง 04:00 น. กรุณาบันทึกข้อมูลก่อนเวลาดังกล่าว",
  },
};
