/**
 * Template detail and variable instantiation page gated behind the "templates" flag.
 *
 * Purpose: Inspect a template, fill required variables, and start a new task.
 */

"use client";

import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";

import { TemplateVariableForm } from "@/components/templates/TemplateVariableForm";
import { useFeatureFlag } from "@/hooks/use-feature-flag";
import { useTemplates } from "@/hooks/use-templates";
import { useUiStore } from "@/stores/ui-store";

/** Template detail page for configuring variables and instantiating a task. */
export default function TemplateDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const locale = useUiStore((state) => state.locale);
  const isTh = locale === "th";
  const featureEnabled = useFeatureFlag("templates");

  const templateId = params?.id ?? "";
  const { template, isLoading, isInstantiating, instantiateTemplate } = useTemplates({
    templateId,
    enabled: featureEnabled && Boolean(templateId),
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
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-6 sm:px-6">
      <Link
        href="/templates"
        className="inline-flex items-center gap-1 text-xs text-text-muted hover:text-text"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        {isTh ? "กลับไปยังเทมเพลต" : "Back to templates"}
      </Link>

      {isLoading || !template ? (
        <div className="h-48 animate-pulse rounded-xl border border-border bg-surface-elevated" />
      ) : (
        <div className="space-y-6 rounded-xl border border-border bg-surface p-6">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <span className="rounded-full bg-surface-elevated px-2.5 py-0.5 text-xs text-text-muted">
                {template.category}
              </span>
              <span className="rounded-full bg-primary/10 px-2 py-0.5 text-xs text-primary">
                {template.mode}
              </span>
            </div>
            <h1 className="text-2xl font-semibold text-text">{template.title}</h1>
            <p className="text-sm text-text-muted">{template.description}</p>
          </div>

          <TemplateVariableForm
            variables={template.variables}
            defaultTitle={template.title}
            isSubmitting={isInstantiating}
            onSubmit={async (input) => {
              const task = await instantiateTemplate(template.id, input);
              router.push(`/tasks/${task.id}`);
            }}
            locale={locale}
          />
        </div>
      )}
    </div>
  );
}
