/**
 * Vitest configuration for @agent/web unit and component tests.
 *
 * Purpose: Configure jsdom test environment, React plugin, @/* alias, and v8 coverage thresholds.
 * Note: setupFiles is omitted here to avoid referencing an un-manifested setup file.
 */

import path from "node:path";
import { fileURLToPath } from "node:url";

import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

const currentDir = path.dirname(fileURLToPath(import.meta.url));

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(currentDir, "./src"),
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    testTimeout: 15000,
    include: ["src/**/*.test.{ts,tsx}"],
    exclude: ["node_modules", ".next", "e2e/**"],
    coverage: {
      provider: "v8",
      reporter: ["text", "lcov"],
      include: ["src/**/*.{ts,tsx}"],
      exclude: ["src/**/*.test.{ts,tsx}", "src/i18n/messages/**"],
    },
  },
});
