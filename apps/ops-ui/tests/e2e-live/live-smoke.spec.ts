/**
 * Live no-mock smoke for C6 sign-off.
 * No page.route intercepts: this hits the real RUNS_API backend through Next.
 */
import { test, expect } from "@playwright/test";

type LiveEnv = {
  runId: string;
  traceId: string;
  baseRunId: string;
  candRunId: string;
};

function mustEnv(name: string): string {
  const value = process.env[name];
  if (!value) {
    throw new Error(`missing required live env: ${name}`);
  }
  return value;
}

function liveEnv(): LiveEnv {
  return {
    runId: mustEnv("C6_LIVE_RUN_ID"),
    traceId: mustEnv("C6_LIVE_TRACE_ID"),
    baseRunId: mustEnv("C6_LIVE_BASE_RUN_ID"),
    candRunId: mustEnv("C6_LIVE_CAND_RUN_ID"),
  };
}

test.describe.configure({ mode: "serial" });

test.describe("c6 live no-mock smoke", () => {
  const ids = liveEnv();

  test("runs page loads from real backend", async ({ page }) => {
    await page.goto("/runs");
    await expect(page.getByRole("heading", { name: "Runs" })).toBeVisible({ timeout: 10_000 });
    await expect(page.getByText("Failed to load runs.")).toHaveCount(0);
  });

  test("run detail page loads known live run", async ({ page }) => {
    await page.goto(`/runs/${encodeURIComponent(ids.runId)}`);
    await expect(page.getByRole("heading", { name: ids.runId })).toBeVisible({ timeout: 10_000 });
    await expect(page.getByRole("link", { name: /View Trace/i })).toBeVisible();
  });

  test("trace page renders known live trace", async ({ page }) => {
    await page.goto(`/traces/${encodeURIComponent(ids.traceId)}?step=0`);
    await expect(page.getByRole("heading", { name: ids.traceId })).toBeVisible({ timeout: 10_000 });
    await expect(page.getByText("Step 0")).toBeVisible({ timeout: 10_000 });
  });

  test("compare page renders known live run pair", async ({ page }) => {
    const qs = new URLSearchParams({ base: ids.baseRunId, cand: ids.candRunId });
    await page.goto(`/compare?${qs}`);
    await expect(page.getByRole("heading", { name: "Compare" })).toBeVisible({ timeout: 10_000 });
    await expect(page.getByRole("link", { name: ids.baseRunId })).toBeVisible({ timeout: 10_000 });
    await expect(page.getByRole("link", { name: ids.candRunId })).toBeVisible({ timeout: 10_000 });
    await expect(page.getByText("Failed to compare runs.")).toHaveCount(0);
  });

  test("leaderboard page loads from real backend", async ({ page }) => {
    await page.goto("/leaderboard");
    await expect(page.getByRole("heading", { name: "Leaderboard" })).toBeVisible({ timeout: 10_000 });
    await expect(page.getByText("Failed to load leaderboard.")).toHaveCount(0);
  });
});
