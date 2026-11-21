import axe, { type AxeResults, type RunOptions } from "axe-core";
import { expect } from "vitest";

/**
 * Runs axe-core accessibility checks on a rendered DOM container and asserts zero violations.
 */
export async function expectNoA11yViolations(
  container: HTMLElement,
  options?: RunOptions,
): Promise<AxeResults> {
  const results = await axe.run(container, {
    rules: {
      // jsdom does not compute layout/color-contrast accurately across CSS variables
      "color-contrast": { enabled: false },
    },
    ...options,
  });

  if (results.violations.length > 0) {
    const summary = results.violations
      .map((v) => `${v.id} (${v.impact ?? "unknown"}): ${v.description}`)
      .join("\n");
    expect(results.violations, `Accessibility violations:\n${summary}`).toEqual([]);
  }

  return results;
}
