import { useState, type ComponentType } from "react";
import { Pagination, type PaginationProps } from "./Pagination";

interface Meta<T> {
  title: string;
  component: ComponentType<T>;
}

interface StoryObj<T> {
  args?: Partial<T>;
  render?: (args: T) => React.ReactNode;
}

const meta: Meta<PaginationProps> = {
  title: "Components/Pagination",
  component: Pagination,
};

export default meta;

export const Default: StoryObj<PaginationProps> = {
  render: () => {
    const [page, setPage] = useState(3);
    return <Pagination page={page} totalPages={12} onPageChange={setPage} />;
  },
};

export const WithLoadMore: StoryObj<PaginationProps> = {
  args: {
    page: 2,
    totalPages: 8,
    hasMore: true,
    onPageChange: () => {},
    onLoadMore: () => {},
  },
};

export const DarkMode: StoryObj<PaginationProps> = {
  render: () => (
    <div className="dark rounded-xl bg-bg p-6">
      <Pagination page={5} totalPages={20} onPageChange={() => {}} hasMore onLoadMore={() => {}} />
    </div>
  ),
};

export const ThaiLongText: StoryObj<PaginationProps> = {
  args: {
    page: 4,
    totalPages: 15,
    hasMore: true,
    loadMoreLabel: "โหลดรายการเพิ่มเติมจากฐานข้อมูลทั้งหมด",
    "aria-label": "การนำทางหน้าเอกสาร",
    onPageChange: () => {},
    onLoadMore: () => {},
  },
};
