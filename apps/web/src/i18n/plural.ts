/**
 * CLDR plural category selection and message formatting.
 *
 * Supports `th`, `en`, and multi-form CLDR locales (`ar` 6 forms, `ru`, `pl`).
 */

export type PluralCategory = Intl.LDMLPluralRule;

export type PluralForms = Partial<Record<PluralCategory, string>> & {
  readonly other: string;
};

/** Select the CLDR plural rule category for a numeric count and locale. */
export function selectPluralCategory(
  count: number,
  locale: string,
): PluralCategory {
  return new Intl.PluralRules(locale).select(count);
}

/** Format a pluralized message by picking the matching CLDR form and replacing `{count}`. */
export function formatPlural(
  count: number,
  forms: PluralForms,
  locale: string,
): string {
  const category = selectPluralCategory(count, locale);
  const template = forms[category] ?? forms.other;
  const formattedCount = new Intl.NumberFormat(locale).format(count);
  return template.replace(/\{count\}/g, formattedCount);
}
