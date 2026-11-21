import type { ComponentType } from "react";
import { FileDropzone, type FileDropzoneProps } from "./FileDropzone";

interface Meta<T> {
  title: string;
  component: ComponentType<T>;
}

interface StoryObj<T> {
  args?: Partial<T>;
  render?: (args: T) => React.ReactNode;
}

const meta: Meta<FileDropzoneProps> = {
  title: "Components/FileDropzone",
  component: FileDropzone,
};

export default meta;

export const Default: StoryObj<FileDropzoneProps> = {
  args: {
    accept: ["image/*", ".pdf"],
    maxSizeBytes: 5 * 1024 * 1024,
    description: "PNG, JPG, or PDF up to 5 MB",
  },
};

export const Disabled: StoryObj<FileDropzoneProps> = {
  args: {
    disabled: true,
    description: "Uploads are disabled while processing.",
  },
};

export const DarkMode: StoryObj<FileDropzoneProps> = {
  render: () => (
    <div className="dark rounded-xl bg-bg p-6">
      <FileDropzone
        accept={[".csv", ".json"]}
        description="Drop CSV or JSON datasets here"
      />
    </div>
  ),
};

export const ThaiLongText: StoryObj<FileDropzoneProps> = {
  args: {
    label: "ลากและวางไฟล์เอกสารหรือรูปภาพลงในพื้นที่นี้ หรือกดปุ่มเพื่อเลือกไฟล์จากเครื่องของคุณ",
    description: "รองรับไฟล์ PDF, PNG และ JPG ขนาดไม่เกิน 10 เมกะไบต์ต่อไฟล์",
    accept: [".pdf", "image/*"],
  },
};
