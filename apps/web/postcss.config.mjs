/**
 * PostCSS configuration for Tailwind CSS and Autoprefixer.
 *
 * Purpose: Process Tailwind directives and vendor prefixes during Next.js builds and Vitest/Playwright runs.
 */

const config = {
  plugins: {
    tailwindcss: {},
    autoprefixer: {},
  },
};

export default config;
