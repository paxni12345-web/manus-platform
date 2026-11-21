/**
 * Dynamic variable form for instantiating a task from a template.
 *
 * Purpose: Render template variables with default values and block submit when required fields are empty.
 */

"use client";

import { useEffect, useId, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/Button";
import type { InstantiateTemplateInput, TemplateVariable } from "@/hooks/use-templates";
import type { Locale } from "@/i18n/config";

export interface TemplateVariableFormProps {
  readonly variables: readonly TemplateVariable[];
  readonly defaultTitle?: string;
  readonly isSubmitting?: boolean;
  readonly onSubmit: (input: InstantiateTemplateInput) => Promise<void> | void;
  readonly locale?: Locale;
}

function buildInitialValues(variables: readonly TemplateVariable[]): Record<string, string> {
  const initial: Record<string, string> = {};
  for (const v of variables) {
    initial[v.name] = v.default_value ?? "";
  }
  return initial;
}

/** Validated form collecting template variable values before task instantiation. */
export function TemplateVariableForm({
  variables,
  defaultTitle = "",
  isSubmitting = false,
  onSubmit,
  locale = "th",
}: TemplateVariableFormProps) {
  const isTh = locale === "th";
  const baseId = useId();
  const titleId = `${baseId}-title`;

  const [title, setTitle] = useState(defaultTitle);
  const [values, setValues] = useState<Record<string, string>>(() =>
    buildInitialValues(variables),
  );
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setValues(buildInitialValues(variables));
    setError(null);
  }, [variables]);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    const missing = variables.filter((v) => v.required && !(values[v.name] ?? "").trim());
    if (missing.length > 0) {
      const names = missing.map((m) => m.label).join(", ");
      setError(
        isTh ? `กรุณากรอกช่องที่จำเป็น: ${names}` : `Required fields cannot be empty: ${names}`,
      );
      return;
    }

    setError(null);
    const trimmedTitle = title.trim();
    await onSubmit({
      variables: values,
      ...(trimmedTitle ? { title: trimmedTitle } : {}),
    });
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div className="space-y-1.5">
        <label htmlFor={titleId} className="block text-sm font-medium text-text">
          {isTh ? "ชื่องาน (ไม่บังคับ)" : "Task title (optional)"}
        </label>
        <input
          id={titleId}
          type="text"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
        />
      </div>

      {variables.map((v) => {
        const fieldId = `${baseId}-${v.name}`;
        return (
          <div key={v.name} className="space-y-1.5">
            <label htmlFor={fieldId} className="block text-sm font-medium text-text">
              {v.label}
              {v.required && <span className="ml-1 text-danger">*</span>}
            </label>
            <input
              id={fieldId}
              type="text"
              aria-required={v.required || undefined}
              value={values[v.name] ?? ""}
              onChange={(e) =>
                setValues((prev) => ({ ...prev, [v.name]: e.target.value }))
              }
              className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
            />
          </div>
        );
      })}

      {error && (
        <p role="alert" className="text-xs text-danger">
          {error}
        </p>
      )}

      <Button type="submit" loading={isSubmitting}>
        {isTh ? "สร้างงานจากเทมเพลต" : "Start task from template"}
      </Button>
    </form>
  );
}
