import type { ReactNode } from "react";
import { Calendar, type CalendarProps } from "./Calendar";

type Meta<T> = {
  title: string;
  component: (props: T) => ReactNode;
  args?: Partial<T>;
};

type StoryObj<T> = {
  args?: Partial<T>;
  render?: (args: T) => ReactNode;
};

const meta: Meta<CalendarProps> = {
  title: "Components/Calendar",
  component: Calendar,
  args: {
    defaultValue: new Date(2026, 4, 15),
    locale: "en",
  },
};

export default meta;

export const Default: StoryObj<CalendarProps> = {};

export const ThaiBuddhistEra: StoryObj<CalendarProps> = {
  args: {
    locale: "th",
    defaultValue: new Date(2026, 4, 15),
  },
};

export const DarkMode: StoryObj<CalendarProps> = {
  render: () => (
    <div className="dark bg-bg p-4 rounded-lg inline-block" data-theme="dark">
      <Calendar locale="en" defaultValue={new Date(2026, 4, 15)} />
    </div>
  ),
};

export const ThaiLongText: StoryObj<CalendarProps> = {
  render: () => (
    <div className="flex flex-col gap-2">
      <p className="text-sm text-text">
        กรุณาเลือกวันที่นัดหมายสำหรับการยื่นคำร้องขอรับบริการล่วงหน้าตามปีงบประมาณ
      </p>
      <Calendar locale="th" defaultValue={new Date(2026, 10, 21)} />
    </div>
  ),
};
