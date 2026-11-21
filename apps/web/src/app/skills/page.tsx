/**
 * Skills catalog page for browsing, installing, and toggling skills.
 *
 * Purpose: Provide the main skills marketplace/registry UI gated behind `skills` feature flag.
 */

"use client";

import { Sparkles } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { SkillInstallDialog } from "@/components/skills/SkillInstallDialog";
import { SkillList } from "@/components/skills/SkillList";
import { useToast } from "@/components/ui/Toast";
import { useFeatureFlag } from "@/hooks/use-feature-flag";
import { useSkills, type SkillItem } from "@/hooks/use-skills";

/** Skills catalog page gated behind the default-OFF `skills` feature flag. */
export default function SkillsPage() {
  const enabled = useFeatureFlag("skills");
  const { toast } = useToast();
  const { skills, isLoading, error, installSkill, uninstallSkill, toggleSkill } = useSkills({
    enabled,
  });

  const [installTarget, setInstallTarget] = useState<SkillItem | null>(null);
  const [busy, setBusy] = useState(false);

  if (!enabled) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12 text-center space-y-4">
        <Sparkles className="mx-auto h-10 w-10 text-text-muted" aria-hidden="true" />
        <h1 className="text-xl font-semibold text-text">Skills are not enabled</h1>
        <p className="text-sm text-text-muted">
          This feature is currently disabled for your workspace.
        </p>
        <Link href="/" className="inline-block text-sm font-medium text-primary hover:underline">
          Back to home
        </Link>
      </div>
    );
  }

  const handleConfirmInstall = async (skill: SkillItem) => {
    setBusy(true);
    try {
      await installSkill(skill.id);
      toast({ title: `Installed ${skill.name}`, variant: "success" });
    } finally {
      setBusy(false);
    }
  };

  const handleUninstall = async (skill: SkillItem) => {
    setBusy(true);
    try {
      await uninstallSkill(skill.id);
      toast({ title: `Uninstalled ${skill.name}`, variant: "success" });
    } catch (err) {
      toast({
        title: err instanceof Error ? err.message : "Failed to uninstall skill",
        variant: "error",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleToggle = async (skill: SkillItem) => {
    setBusy(true);
    try {
      await toggleSkill(skill.id, !skill.enabled);
      toast({
        title: `${skill.enabled ? "Disabled" : "Enabled"} ${skill.name}`,
        variant: "success",
      });
    } catch (err) {
      toast({
        title: err instanceof Error ? err.message : "Failed to update skill",
        variant: "error",
      });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-6 sm:px-6">
      <header>
        <h1 className="text-2xl font-semibold text-text">Skills</h1>
        <p className="text-sm text-text-muted">
          Extend agent capabilities with built-in, personal, and organization skills.
        </p>
      </header>

      {error && (
        <div role="alert" className="rounded-lg border border-danger/30 bg-danger/10 p-4 text-sm text-danger">
          {error.message}
        </div>
      )}

      {isLoading ? (
        <div className="rounded-xl border border-border bg-surface p-8 text-center text-sm text-text-muted">
          Loading skills...
        </div>
      ) : (
        <SkillList
          skills={skills}
          onInstall={(skill) => setInstallTarget(skill)}
          onUninstall={handleUninstall}
          onToggle={handleToggle}
          busy={busy}
        />
      )}

      <SkillInstallDialog
        open={installTarget !== null}
        onOpenChange={(open) => {
          if (!open) setInstallTarget(null);
        }}
        skill={installTarget}
        onConfirm={handleConfirmInstall}
        loading={busy}
      />
    </div>
  );
}
