import { defineConfig } from "@playwright/test";
import { basePlaywrightConfig } from "./playwright.shared";

/**
 * Playwright config for E2E UX harness.
 * Seeds fixture API responses via route intercepts; headless deterministic.
 * Owns the Next dev server so `pnpm test:e2e` is a complete gate command.
 */
export default defineConfig(basePlaywrightConfig("./tests/e2e", "fixture"));
