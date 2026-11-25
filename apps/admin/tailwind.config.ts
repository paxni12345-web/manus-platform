/**
 * Tailwind CSS configuration for @agent/admin using the shared @agent/ui preset.
 */

import type { Config } from "tailwindcss";
import uiPreset from "@agent/ui/preset";

const config: Config = {
  presets: [uiPreset],
  content: [
    "./src/**/*.{ts,tsx,mdx}",
    "../../packages/ui/src/**/*.{ts,tsx}",
  ],
  plugins: [],
};

export default config;
