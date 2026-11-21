/**
 * Task templates gallery page gated behind the default-OFF "templates" feature flag.
 *
 * Purpose: Browse and filter reusable task templates by category.
 */

"use client";

import Link from "next/link";
import { useState } from "react";

import { TemplateGallery } from "@/components/templates/TemplateGallery";
import { useFeatureFlag } from "@/hooks/use-feature-flag";
import { useTemplates } from "@/hooks/use-templates";
import { useUiStore } from "@/stores/ui-store";

/** Templates directory page displaying filterable task templates. */
export default function TemplatesPage() {
  const locale = useUiStore((state) => state.locale);
  const isTh = locale === "th";
  const featureEnabled = useFeatureFlag("templates");
  const [category, setCategory] = useState("");

  const { templates, isLoading } = useTemplates({
    enabled: featureEnabled,
  });

  if (!featureEnabled) {
    return (
      <div className="mx-auto max-w-3xl space-y-4 px-4 py-12 text-center">
        <h1 className="text-xl font-semibold text-text">
          {isTh ? "ฟีเจอร์เทมเพลตยังไม่เปิดใช้งาน" : "Templates feature is disabled"}
        </h1>
        <Link href="/" className="text-sm text-primary hover:underline">
          {isTh ? "กลับหน้าหลัก" : "Back to home"}
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-6 sm:px-6">
      <div>
        <h1 className="text-2xl font-semibold text-text">
          {isTh ? "เทมเพลตงาน" : "Task Templates"}
        </h1>
        <p className="text-sm text-text-muted">
          {isTh
            ? "เลือกเทมเพลตสำเร็จรูปเพื่อเริ่มงานได้อย่างรวดเร็ว"
            : "Pick a prebuilt template to launch a task quickly."}
        </p>
      </div>

      <TemplateGallery
        templates={templates}
        selectedCategory={category}
        onCategoryChange={setCategory}
        isLoading={isLoading}
        locale={locale}
      />
    </div>
  );
}
