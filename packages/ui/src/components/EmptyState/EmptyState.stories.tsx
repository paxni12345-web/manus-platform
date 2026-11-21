import type { ComponentType } from "react";
import { FolderPlus, Search } from "lucide-react";
import { EmptyState, type EmptyStateProps } from "./EmptyState";

interface Meta<T> {
  title: string;
  component: ComponentType<T>;
}

interface StoryObj<T> {
  args?: Partial<T>;
  render?: (args: T) => React.ReactNode;
}

const meta: Meta<EmptyStateProps> = {
  title: "Components/EmptyState",
  component: EmptyState,
};

export default meta;

export const Default: StoryObj<EmptyStateProps> = {
  args: {
    title: "No projects yet",
    description: "Create your first workspace project to start running tasks and agents.",
    action: (
      <button
        type="button"
        className="rounded-md bg-primary px-3 py-1.5 text-sm font-medium text-primary-foreground"
      >
        New project
      </button>
    ),
  },
};

export const WithCustomIconAndSecondaryAction: StoryObj<EmptyStateProps> = {
  args: {
    icon: <Search className="h-5 w-5" />,
    title: "No matching results",
    description: "Try adjusting your search query or clearing active filters.",
    size: "lg",
    action: (
      <button
        type="button"
        className="rounded-md bg-primary px-3 py-1.5 text-sm font-medium text-primary-foreground"
      >
        Clear filters
      </button>
    ),
    secondaryAction: (
      <button
        type="button"
        className="rounded-md border border-border bg-surface-elevated px-3 py-1.5 text-sm font-medium text-text"
      >
        Reset view
      </button>
    ),
  },
};

export const DarkMode: StoryObj<EmptyStateProps> = {
  render: () => (
    <div className="dark rounded-xl bg-bg p-6">
      <EmptyState
        icon={<FolderPlus className="h-5 w-5" />}
        title="No files uploaded"
        description="Drag and drop documents here or browse from your computer."
        action={
          <button
            type="button"
            className="rounded-md bg-primary px-3 py-1.5 text-sm font-medium text-primary-foreground"
          >
            Upload file
          </button>
        }
      />
    </div>
  ),
};

export const ThaiLongText: StoryObj<EmptyStateProps> = {
  args: {
    title: "ยังไม่มีข้อมูลโครงการหรือรายการงานในพื้นที่ทำงานนี้",
    description:
      "คุณสามารถเริ่มต้นสร้างโครงการใหม่หรือนำเข้าข้อมูลจากไฟล์ที่มีอยู่เพื่อเริ่มการทำงานร่วมกับผู้ช่วยอัจฉริยะได้ทันที",
    action: (
      <button
        type="button"
        className="rounded-md bg-primary px-3 py-1.5 text-sm font-medium text-primary-foreground"
      >
        สร้างโครงการใหม่
      </button>
    ),
  },
};
