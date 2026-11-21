/**
 * User memory management page gated behind the default-OFF "memory" feature flag.
 *
 * Purpose: Search, create, edit, export, toggle, and forget user memories.
 */

"use client";

import { ArrowRight, Download, Plus, Search, Trash2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { ForgetConfirmDialog } from "@/components/memory/ForgetConfirmDialog";
import { MemoryEditor } from "@/components/memory/MemoryEditor";
import { MemoryList } from "@/components/memory/MemoryList";
import { Button } from "@/components/ui/Button";
import { useFeatureFlag } from "@/hooks/use-feature-flag";
import { useMemory, type CreateMemoryInput, type MemoryItem } from "@/hooks/use-memory";
import { useUiStore } from "@/stores/ui-store";

/** Memory management page with CRUD, search, JSON export, and forget-all safeguard. */
export default function MemoryPage() {
  const locale = useUiStore((state) => state.locale);
  const isTh = locale === "th";
  const featureEnabled = useFeatureFlag("memory");
  const knowledgeEnabled = useFeatureFlag("knowledge");

  const [search, setSearch] = useState("");
  const [editorOpen, setEditorOpen] = useState(false);
  const [editingItem, setEditingItem] = useState<MemoryItem | null>(null);
  const [forgetMode, setForgetMode] = useState<"single" | "all" | null>(null);
  const [deletingItem, setDeletingItem] = useState<MemoryItem | null>(null);

  const {
    memories,
    memoryEnabled,
    isLoading,
    createMemory,
    updateMemory,
    deleteMemory,
    setMemoryEnabled,
    exportMemories,
  } = useMemory({ search, enabled: featureEnabled });

  if (!featureEnabled) {
    return (
      <div className="mx-auto max-w-3xl space-y-4 px-4 py-12 text-center">
        <h1 className="text-xl font-semibold text-text">
          {isTh ? "ฟีเจอร์ความจำยังไม่เปิดใช้งาน" : "Memory feature is disabled"}
        </h1>
        <Link href="/" className="text-sm text-primary hover:underline">
          {isTh ? "กลับหน้าหลัก" : "Back to home"}
        </Link>
      </div>
    );
  }

  const handleSave = async (input: CreateMemoryInput) => {
    if (editingItem) {
      await updateMemory(editingItem.id, input);
    } else {
      await createMemory(input);
    }
  };

  const handleExport = async () => {
    const payload = await exportMemories();
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "memories-export.json";
    link.click();
    URL.revokeObjectURL(url);
  };

  const handleConfirmForget = async () => {
    if (forgetMode === "single" && deletingItem) {
      await deleteMemory(deletingItem.id);
    } else if (forgetMode === "all") {
      await Promise.all(memories.map((m) => deleteMemory(m.id)));
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6 px-4 py-6 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-text">
            {isTh ? "ความจำของฉัน" : "Memory"}
          </h1>
          <p className="text-sm text-text-muted">
            {isTh
              ? "จัดการสิ่งที่ผู้ช่วยจดจำเกี่ยวกับคุณ"
              : "Manage preferences and facts remembered across tasks."}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant={memoryEnabled ? "secondary" : "outline"}
            size="sm"
            onClick={() => void setMemoryEnabled(!memoryEnabled)}
          >
            {memoryEnabled
              ? isTh
                ? "เปิดใช้งานความจำ"
                : "Memory: ON"
              : isTh
                ? "ปิดใช้งานความจำ"
                : "Memory: OFF"}
          </Button>
          {knowledgeEnabled && (
            <Link href="/memory/knowledge">
              <Button variant="outline" size="sm" rightIcon={<ArrowRight className="h-3.5 w-3.5" />}>
                {isTh ? "คลังความรู้" : "Knowledge Base"}
              </Button>
            </Link>
          )}
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-text-muted" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={isTh ? "ค้นหาความจำ..." : "Search memories..."}
            className="w-full rounded-md border border-border bg-surface py-2 pl-9 pr-3 text-sm text-text focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => void handleExport()}
            leftIcon={<Download className="h-3.5 w-3.5" />}
          >
            {isTh ? "ส่งออก JSON" : "Export JSON"}
          </Button>
          <Button
            variant="danger"
            size="sm"
            disabled={memories.length === 0}
            onClick={() => {
              setDeletingItem(null);
              setForgetMode("all");
            }}
            leftIcon={<Trash2 className="h-3.5 w-3.5" />}
          >
            {isTh ? "ลบทั้งหมด" : "Forget All"}
          </Button>
          <Button
            size="sm"
            onClick={() => {
              setEditingItem(null);
              setEditorOpen(true);
            }}
            leftIcon={<Plus className="h-3.5 w-3.5" />}
          >
            {isTh ? "เพิ่มความจำ" : "Add memory"}
          </Button>
        </div>
      </div>

      <MemoryList
        items={memories}
        isLoading={isLoading}
        onEdit={(item) => {
          setEditingItem(item);
          setEditorOpen(true);
        }}
        onDelete={(item) => {
          setDeletingItem(item);
          setForgetMode("single");
        }}
        locale={locale}
      />

      <MemoryEditor
        open={editorOpen}
        onOpenChange={setEditorOpen}
        initialItem={editingItem}
        onSave={handleSave}
        locale={locale}
      />

      <ForgetConfirmDialog
        open={forgetMode !== null}
        onOpenChange={(open) => {
          if (!open) setForgetMode(null);
        }}
        mode={forgetMode ?? "single"}
        itemLabel={deletingItem?.content.slice(0, 40)}
        onConfirm={handleConfirmForget}
        locale={locale}
      />
    </div>
  );
}
