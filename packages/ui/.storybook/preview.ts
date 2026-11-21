/**
 * Storybook preview configuration for @agent/ui.
 * Sets up light/dark/high-contrast themes, th/en locales, and mobile viewports.
 */

import "../src/tokens/themes.css";

export interface PreviewConfig {
  globalTypes: Record<string, unknown>;
  parameters: Record<string, unknown>;
}

const preview: PreviewConfig = {
  globalTypes: {
    theme: {
      description: "Global color theme",
      defaultValue: "light",
      toolbar: {
        title: "Theme",
        icon: "circlehollow",
        items: ["light", "dark", "high-contrast"],
        dynamicTitle: true,
      },
    },
    locale: {
      description: "Internationalization locale",
      defaultValue: "th",
      toolbar: {
        title: "Locale",
        icon: "globe",
        items: [
          { value: "th", title: "ไทย (TH)" },
          { value: "en", title: "English (EN)" },
        ],
        dynamicTitle: true,
      },
    },
  },
  parameters: {
    actions: { argTypesRegex: "^on[A-Z].*" },
    controls: {
      matchers: {
        color: /(background|color)$/i,
        date: /Date$/i,
      },
    },
    viewport: {
      viewports: {
        mobile: {
          name: "Mobile (375px)",
          styles: { width: "375px", height: "812px" },
        },
        tablet: {
          name: "Tablet (768px)",
          styles: { width: "768px", height: "1024px" },
        },
        desktop: {
          name: "Desktop (1280px)",
          styles: { width: "1280px", height: "800px" },
        },
      },
    },
    a11y: {
      config: {
        rules: [{ id: "color-contrast", enabled: true }],
      },
    },
  },
};

export default preview;
