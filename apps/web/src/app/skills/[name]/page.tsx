/**
 * Skill detail page displaying sanitized markdown documentation and install confirmation.
 *
 * Purpose: Render a single skill identified by route param `[name]`.
 */

"use client";

import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";

import { SkillDetail } from "@/components/skills/SkillDetail";
import { SkillInstallDialog } from "@/components/skills/SkillInstallDialog";
import { useToast } from "@/components/ui/Toast";
import { useFeatureFlag } from "@/hooks/use-feature-flag";
import { useSkills, type SkillItem } from "@/hooks/use-skills";

/** Skill detail route gated behind the default-OFF `skills` feature flag. */
export default function SkillDetailPage() {
  const enabled = useFeatureFlag("skills");
  const params = useParams<{ name: string }>();
  const skillName = params?.name ? decodeURIComponent(params.name) : "";
  const { toast } = useToast();

  const { skills, isLoading, installSkill, uninstallSkill, toggleSkill } = useSkills({ enabled });
  const [installTarget, setInstallTarget] = useState<SkillItem | null>(null);
  const [busy, setBusy] = useState(false);

  if (!enabled) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12 text-center space-y-4">
        <h1 className="text-xl font-semibold text-text">Skills are not enabled</h1>
        <Link href="/" className="inline-block text-sm font-medium text-primary hover:underline">
          Back to home
        </Link>
      </div>
    );
  }

  const skill = skills.find((s) => s.name === skillName || s.id === skillName) ?? null;

  if (isLoading) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-8 text-sm text-text-muted">
        Loading skill details...
      </div>
    );
  }

  if (!skill) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12 text-center space-y-4">
        <h1 className="text-xl font-semibold text-text">Skill not found</h1>
        <Link
          href="/skills"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-primary hover:underline"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to skills
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-6 sm:px-6">
      <Link
        href="/skills"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-text-muted hover:text-text"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        Back to skills
      </Link>

      <SkillDetail
        skill={skill}
        onInstall={(target) => setInstallTarget(target)}
        onUninstall={async (target) => {
          setBusy(true);
          try {
            await uninstallSkill(target.id);
            toast({ title: `Uninstalled ${target.name}`, variant: "success" });
          } finally {
            setBusy(false);
          }
        }}
        onToggle={async (target) => {
          setBusy(true);
          try {
            await toggleSkill(target.id, !target.enabled);
          } finally {
            setBusy(false);
          }
        }}
        busy={busy}
      />

      <SkillInstallDialog
        open={installTarget !== null}
        onOpenChange={(open) => {
          if (!open) setInstallTarget(null);
        }}
        skill={installTarget}
        onConfirm={async (target) => {
          setBusy(true);
          try {
            await installSkill(target.id);
            toast({ title: `Installed ${target.name}`, variant: "success" });
          } finally {
            setBusy(false);
          }
        }}
        loading={busy}
      />
    </div>
  );
}
