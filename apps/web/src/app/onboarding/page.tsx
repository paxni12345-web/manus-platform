/**
 * Workspace onboarding checklist page gated by the `onboarding` feature flag.
 */

"use client";

import { useState } from "react";

import { NotFoundState } from "@/components/common/NotFoundState";
import {
  OnboardingChecklist,
  type OnboardingStep,
} from "@/components/common/OnboardingChecklist";
import { useFeatureFlag } from "@/hooks/use-feature-flag";

const INITIAL_STEPS: readonly OnboardingStep[] = [
  {
    id: "profile",
    title: "Complete your profile",
    description: "Set your display name and preferred language.",
    completed: false,
    href: "/settings",
  },
  {
    id: "api-key",
    title: "Create an API key",
    description: "Generate a token for CLI and SDK automation.",
    completed: false,
    href: "/settings/api-keys",
  },
  {
    id: "first-task",
    title: "Run your first agent task",
    description: "Launch a task from the main workspace.",
    completed: false,
    href: "/",
  },
];

/** Interactive onboarding checklist page. */
export default function OnboardingPage() {
  const enabled = useFeatureFlag("onboarding");
  const [steps, setSteps] = useState<readonly OnboardingStep[]>(INITIAL_STEPS);
  const [dismissed, setDismissed] = useState(false);

  if (!enabled) {
    return (
      <main className="mx-auto max-w-3xl px-4 py-10">
        <NotFoundState
          title="Onboarding unavailable"
          description="The onboarding guide is currently disabled."
        />
      </main>
    );
  }

  const toggleStep = (stepId: string) => {
    setSteps((prev) =>
      prev.map((step) =>
        step.id === stepId ? { ...step, completed: !step.completed } : step,
      ),
    );
  };

  return (
    <main className="mx-auto max-w-3xl space-y-6 px-4 py-8">
      <div>
        <h1 className="text-2xl font-semibold text-text">Welcome to Manus</h1>
        <p className="text-sm text-text-muted">
          Follow these steps to configure your workspace.
        </p>
      </div>

      {dismissed ? (
        <div className="rounded-lg border border-border bg-surface p-6 text-sm text-text-muted">
          Checklist dismissed. You can return anytime from the navigation menu.
        </div>
      ) : (
        <OnboardingChecklist
          steps={steps}
          onToggleStep={toggleStep}
          onDismiss={() => setDismissed(true)}
        />
      )}
    </main>
  );
}
