import { Check } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "../../utils/cn";
import { focusRingClass } from "../../utils/focus";
import { useControllable } from "../../utils/use-controllable";

export interface StepItem {
  id: string;
  title: string;
  description?: string;
  content?: ReactNode;
}

export interface StepperProps {
  steps: StepItem[];
  activeStep?: number;
  defaultStep?: number;
  onStepChange?: (step: number) => void;
  onComplete?: () => void;
  prevLabel?: string;
  nextLabel?: string;
  completeLabel?: string;
  allowStepClick?: boolean;
  className?: string;
}

/**
 * Multi-step wizard stepper with accessible step indicators and Previous/Next navigation.
 */
export function Stepper({
  steps,
  activeStep,
  defaultStep = 0,
  onStepChange,
  onComplete,
  prevLabel = "Previous",
  nextLabel = "Next",
  completeLabel = "Complete",
  allowStepClick = false,
  className,
}: StepperProps) {
  const [currentStep, setCurrentStep] = useControllable<number>({
    value: activeStep,
    defaultValue: defaultStep,
    onChange: onStepChange,
  });

  const safeIndex = Math.min(Math.max(0, currentStep), Math.max(0, steps.length - 1));
  const currentItem = steps[safeIndex];
  const isFirst = safeIndex === 0;
  const isLast = safeIndex === steps.length - 1;

  const handleNext = () => {
    if (isLast) {
      onComplete?.();
    } else {
      setCurrentStep(safeIndex + 1);
    }
  };

  return (
    <div className={cn("flex flex-col gap-6", className)}>
      <nav aria-label="Progress">
        <ol className="flex flex-wrap items-center gap-4">
          {steps.map((step, idx) => {
            const isCompleted = idx < safeIndex;
            const isCurrent = idx === safeIndex;
            return (
              <li
                key={step.id}
                aria-current={isCurrent ? "step" : undefined}
                className="flex flex-1 min-w-[140px] items-center gap-3"
              >
                <button
                  type="button"
                  disabled={!allowStepClick}
                  onClick={() => allowStepClick && setCurrentStep(idx)}
                  aria-label={`Step ${idx + 1}: ${step.title}`}
                  className={cn(
                    "flex h-8 w-8 shrink-0 items-center justify-center rounded-full border text-xs font-semibold transition-colors",
                    isCompleted && "border-primary bg-primary text-primary-foreground",
                    isCurrent && "border-primary bg-surface-elevated text-primary",
                    !isCompleted && !isCurrent && "border-border bg-surface text-text-muted",
                    allowStepClick ? "cursor-pointer" : "cursor-default",
                    focusRingClass,
                  )}
                >
                  {isCompleted ? <Check aria-hidden="true" className="h-4 w-4" /> : idx + 1}
                </button>
                <div className="flex flex-col">
                  <span
                    className={cn(
                      "text-sm font-medium",
                      isCurrent || isCompleted ? "text-text" : "text-text-muted",
                    )}
                  >
                    {step.title}
                  </span>
                  {step.description ? (
                    <span className="text-xs text-text-muted">{step.description}</span>
                  ) : null}
                </div>
              </li>
            );
          })}
        </ol>
      </nav>

      {currentItem?.content ? (
        <div className="rounded-lg border border-border bg-surface-elevated p-4 text-sm text-text">
          {currentItem.content}
        </div>
      ) : null}

      <div className="flex items-center justify-between gap-3">
        <button
          type="button"
          disabled={isFirst}
          onClick={() => setCurrentStep(Math.max(0, safeIndex - 1))}
          className={cn(
            "rounded-md border border-border bg-surface-elevated px-4 py-2 text-sm font-medium text-text",
            "hover:bg-surface disabled:cursor-not-allowed disabled:opacity-50",
            focusRingClass,
          )}
        >
          {prevLabel}
        </button>
        <button
          type="button"
          onClick={handleNext}
          className={cn(
            "rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground",
            "hover:opacity-90",
            focusRingClass,
          )}
        >
          {isLast ? completeLabel : nextLabel}
        </button>
      </div>
    </div>
  );
}
