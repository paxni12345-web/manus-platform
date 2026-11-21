/**
 * Storybook main configuration for @agent/ui.
 * Configures React Vite builder, stories glob, and a11y + themes addons.
 */

export interface StorybookConfig {
  stories: string[];
  addons: string[];
  framework: {
    name: string;
    options: Record<string, unknown>;
  };
  docs?: {
    autodocs?: string;
  };
}

const config: StorybookConfig = {
  stories: ["../src/components/**/*.stories.@(ts|tsx)"],
  addons: [
    "@storybook/addon-essentials",
    "@storybook/addon-a11y",
    "@storybook/addon-themes",
  ],
  framework: {
    name: "@storybook/react-vite",
    options: {},
  },
  docs: {
    autodocs: "tag",
  },
};

export default config;
