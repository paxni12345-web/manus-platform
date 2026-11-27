"use client";

import {
  cloneElement,
  createContext,
  isValidElement,
  useContext,
  type FormHTMLAttributes,
  type HTMLAttributes,
  type LabelHTMLAttributes,
  type ReactElement,
  type ReactNode,
} from "react";
import type { ZodType } from "zod";
import { mergeAriaIds, useStableId } from "../../utils/a11y";
import { cn } from "../../utils/cn";

export interface FormProps extends FormHTMLAttributes<HTMLFormElement> {
  children: ReactNode;
}

/**
 * Accessible form wrapper with `noValidate` enabled by default for custom validation UI.
 */
export function Form({ noValidate = true, className, children, ...rest }: FormProps) {
  return (
    <form noValidate={noValidate} className={cn("space-y-4", className)} {...rest}>
      {children}
    </form>
  );
}

export interface FormFieldContextValue {
  id: string;
  hintId: string;
  errorId: string;
  describedBy: string | undefined;
  error?: string;
  invalid: boolean;
  required: boolean;
  disabled: boolean;
}

const FormFieldContext = createContext<FormFieldContextValue | null>(null);

export function useFormField(): FormFieldContextValue | null {
  return useContext(FormFieldContext);
}

export interface FormFieldProps extends HTMLAttributes<HTMLDivElement> {
  /** Optional explicit control id. */
  id?: string;
  /** Validation error message for this field. */
  error?: string;
  /** Marks the field as required. */
  required?: boolean;
  /** Marks the field as disabled. */
  disabled?: boolean;
  /** Whether a hint element is rendered inside this field. */
  hasHint?: boolean;
  children: ReactNode;
}

/**
 * Groups label, control, hint, and error message with linked ARIA attributes.
 */
export function FormField({
  id: providedId,
  error,
  required = false,
  disabled = false,
  hasHint = true,
  className,
  children,
  ...rest
}: FormFieldProps) {
  const id = useStableId("field", providedId);
  const hintId = `${id}-hint`;
  const errorId = `${id}-error`;
  const invalid = Boolean(error);
  const describedBy = mergeAriaIds(hasHint ? hintId : undefined, invalid ? errorId : undefined);

  return (
    <FormFieldContext.Provider
      value={{ id, hintId, errorId, describedBy, error, invalid, required, disabled }}
    >
      <div className={cn("space-y-1.5", className)} {...rest}>
        {children}
      </div>
    </FormFieldContext.Provider>
  );
}

export interface FormLabelProps extends LabelHTMLAttributes<HTMLLabelElement> {
  required?: boolean;
}

/**
 * Label associated with the enclosing `FormField` control.
 */
export function FormLabel({ required, className, children, htmlFor, ...rest }: FormLabelProps) {
  const field = useFormField();
  const isRequired = required ?? field?.required ?? false;

  return (
    <label
      htmlFor={htmlFor ?? field?.id}
      className={cn(
        "block text-sm font-medium text-text",
        field?.disabled && "opacity-60",
        className,
      )}
      {...rest}
    >
      {children}
      {isRequired ? (
        <span aria-hidden="true" className="ml-0.5 text-danger">
          *
        </span>
      ) : null}
    </label>
  );
}

export interface FormControlProps {
  children: ReactElement<Record<string, unknown>>;
}

/**
 * Injects `id`, `aria-describedby`, `aria-invalid`, `required`, and `disabled` into a single form control child.
 */
export function FormControl({ children }: FormControlProps) {
  const field = useFormField();
  if (!field || !isValidElement(children)) {
    return children;
  }

  const existingDescribedBy =
    typeof children.props["aria-describedby"] === "string"
      ? children.props["aria-describedby"]
      : undefined;

  return cloneElement(children, {
    id: (children.props.id as string | undefined) ?? field.id,
    "aria-describedby": mergeAriaIds(existingDescribedBy, field.describedBy),
    "aria-invalid": field.invalid ? true : children.props["aria-invalid"],
    required: (children.props.required as boolean | undefined) ?? (field.required || undefined),
    disabled: (children.props.disabled as boolean | undefined) ?? (field.disabled || undefined),
  });
}

export type FormHintProps = HTMLAttributes<HTMLParagraphElement>;

/**
 * Helper hint text linked to the form control via `aria-describedby`.
 */
export function FormHint({ id, className, children, ...rest }: FormHintProps) {
  const field = useFormField();
  return (
    <p
      id={id ?? field?.hintId}
      className={cn("break-words text-xs text-text-muted", className)}
      {...rest}
    >
      {children}
    </p>
  );
}

export type FormErrorProps = HTMLAttributes<HTMLParagraphElement>;

/**
 * Announces field validation errors to screen readers via `role="alert"`.
 */
export function FormError({ id, className, children, ...rest }: FormErrorProps) {
  const field = useFormField();
  const message = children ?? field?.error;
  if (!message) return null;

  return (
    <p
      id={id ?? field?.errorId}
      role="alert"
      aria-live="assertive"
      className={cn("break-words text-xs font-medium text-danger", className)}
      {...rest}
    >
      {message}
    </p>
  );
}

/**
 * Validates form data against a Zod schema and returns a flat map of field errors.
 */
export function validateWithZod<T>(
  schema: ZodType<T>,
  data: unknown,
): { success: true; data: T; errors: Record<string, string> } | { success: false; errors: Record<string, string> } {
  const result = schema.safeParse(data);
  if (result.success) {
    return { success: true, data: result.data, errors: {} };
  }

  const errors: Record<string, string> = {};
  for (const issue of result.error.issues) {
    const key = issue.path.join(".") || "_root";
    if (!errors[key]) {
      errors[key] = issue.message;
    }
  }
  return { success: false, errors };
}
