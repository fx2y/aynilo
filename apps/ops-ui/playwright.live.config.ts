import { defineConfig } from "@playwright/test";
import { basePlaywrightConfig } from "./playwright.shared";

/**
 * Playwright config for live no-mock C6 sign-off.
 * Uses the same app boot path, but points Next at a real RUNS_API backend.
 */
export default defineConfig(basePlaywrightConfig("./tests/e2e-live", "live"));
