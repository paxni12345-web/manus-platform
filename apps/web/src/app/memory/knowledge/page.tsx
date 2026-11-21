/**
 * Knowledge base document upload and ingestion status page gated behind "knowledge" flag.
 *
 * Purpose: Upload documents and monitor live chunking/ingestion status.
 */

"use client";

import { ArrowLeft } from "lucide-react";
import Link from "next/link";

import { IngestionStatus } from "@/components/memory/IngestionStatus";
import { KnowledgeUploader } from "@/components/memory/KnowledgeUploader";
import { useFeatureFlag } from "@/hooks/use-feature-flag";
import { useKnowledge } from "@/hooks/use-knowledge";
import { useUiStore } from "@/stores/ui-store";

/** Knowledge base page for uploading documents and tracking ingestion progress. */
export default function KnowledgePage() {
  const locale = useUiStore((state) => state.locale);
  const isTh = locale === "th";
  const featureEnabled = useFeatureFlag("knowledge");

  const { docs, hasActiveIngest, isLoading, isUploading, uploadDoc, deleteDoc } = useKnowledge({
    enabled: featureEnabled,
  });

  if (!featureEnabled) {
    return (
      <div className="mx-auto max-w-3xl space-y-4 px-4 py-12 text-center">
        <h1 className="text-xl font-semibold text-text">
          {isTh ? "ฟีเจอร์คลังความรู้ยังไม่เปิดใช้งาน" : "Knowledge feature is disabled"}
        </h1>
        <Link href="/" className="text-sm text-primary hover:underline">
          {isTh ? "กลับหน้าหลัก" : "Back to home"}
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6 px-4 py-6 sm:px-6">
      <div className="space-y-1">
        <Link
          href="/memory"
          className="inline-flex items-center gap-1 text-xs text-text-muted hover:text-text"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          {isTh ? "กลับไปยังความจำ" : "Back to memory"}
        </Link>
        <div className="flex items-center justify-between gap-2">
          <h1 className="text-2xl font-semibold text-text">
            {isTh ? "คลังความรู้" : "Knowledge Base"}
          </h1>
          {hasActiveIngest && (
            <span className="text-xs font-medium text-primary">
              {isTh ? "กำลังประมวลผลเอกสาร..." : "Ingesting documents..."}
            </span>
          )}
        </div>
      </div>

      <KnowledgeUploader
        onUpload={async (input) => {
          await uploadDoc(input);
        }}
        isUploading={isUploading}
        locale={locale}
      />

      <IngestionStatus
        docs={docs}
        isLoading={isLoading}
        onDelete={async (id) => {
          await deleteDoc(id);
        }}
        locale={locale}
      />
    </div>
  );
}
