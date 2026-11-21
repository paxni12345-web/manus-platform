import type { ReactNode } from "react";
import { DatePicker, type DatePickerProps } from "./DatePicker";

type Meta<T> = {
  title: string;
  component: (props: T) => ReactNode;
  args?: Partial<T>;
};

type StoryObj<T> = {
  args?: Partial<T>;
  render?: (args: T) => ReactNode;
};

const meta: Meta<DatePickerProps> = {
  title: "Components/DatePicker",
  component: DatePicker,
  args: {
    label: "Start date",
    defaultValue: new Date(2026, 4, 15),
  },
};

export default meta;

export const Default: StoryObj<DatePickerProps> = {};

export const WithError: StoryObj<DatePickerProps> = {
  args: {
    label: "Deadline",
    error: "Date must be in the future.",
  },
};

export const DarkMode: StoryObj<DatePickerProps> = {
  render: () => (
    <div className="dark bg-bg p-4 rounded-lg" data-theme="dark">
      <DatePicker label="Release date" defaultValue={new Date(2026, 4, 15)} />
    </div>
  ),
};

export const ThaiLongText: StoryObj<DatePickerProps> = {
  args: {
    label: "วันที่เริ่มต้นการให้บริการตามสัญญาจ้างประจำปีงบประมาณ",
    locale: "th",
    invalidFormatMessage: "รูปแบบวันที่ไม่ถูกต้อง กรุณาระบุเป็น YYYY-MM-DD",
  },
};
