import type { ReactNode } from "react";
import { Combobox, type ComboboxProps } from "./Combobox";

type Meta<T> = {
  title: string;
  component: (props: T) => ReactNode;
  args?: Partial<T>;
};

type StoryObj<T> = {
  args?: Partial<T>;
  render?: (args: T) => ReactNode;
};

const SAMPLE_OPTIONS = [
  { value: "th", label: "Thailand" },
  { value: "jp", label: "Japan" },
  { value: "sg", label: "Singapore" },
  { value: "us", label: "United States" },
];

const meta: Meta<ComboboxProps> = {
  title: "Components/Combobox",
  component: Combobox,
  args: {
    label: "Country",
    options: SAMPLE_OPTIONS,
    placeholder: "Search country...",
  },
};

export default meta;

export const Default: StoryObj<ComboboxProps> = {};

export const AsyncSearch: StoryObj<ComboboxProps> = {
  args: {
    label: "Async user search",
    loadOptions: async (q) =>
      SAMPLE_OPTIONS.filter((o) => o.label.toLowerCase().includes(q.toLowerCase())),
  },
};

export const DarkMode: StoryObj<ComboboxProps> = {
  render: () => (
    <div className="dark bg-bg p-4 rounded-lg" data-theme="dark">
      <Combobox label="Destination" options={SAMPLE_OPTIONS} />
    </div>
  ),
};

export const ThaiLongText: StoryObj<ComboboxProps> = {
  args: {
    label: "ค้นหาหน่วยงานราชการหรือองค์กรที่รับผิดชอบโครงการ",
    placeholder: "พิมพ์คำค้นหาภาษาไทย...",
    options: [
      { value: "1", label: "สำนักงานพัฒนารัฐบาลดิจิทัล (องค์การมหาชน)" },
      { value: "2", label: "กระทรวงการอุดมศึกษา วิทยาศาสตร์ วิจัยและนวัตกรรม" },
    ],
  },
};
