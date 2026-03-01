import { defineConfig, devices } from "@playwright/test";

/**
 * Playwright config for E2E UX harness.
 * Seeds fixture API responses via route intercepts; headless deterministic.
 */
export default defineConfig({
  testDir: "./tests/e2e",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  workers: process.env.CI ? 2 : undefined,
  reporter: process.env.CI ? "github" : "list",
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000",
    trace: "on-first-retry",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  // No webServer: ops-ui must be started separately for E2E.
  // Run: pnpm dev (port 3000) then: pnpm exec playwright test
});
