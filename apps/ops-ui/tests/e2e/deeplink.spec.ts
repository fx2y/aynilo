/**
 * E2E: deep-link stability contract.
 * Verifies that run/trace/compare links:
 *   1. Load the correct entity without manual URL editing.
 *   2. Copy-to-clipboard button emits the expected URL.
 *   3. step=N param restores correct panel focus.
 *
 * Uses Playwright route intercepts to seed fixture API responses (no live backend).
 */
import { test, expect } from "@playwright/test";

// ── Fixture data ──────────────────────────────────────────────────────────

const FIXTURE_RUN = {
  trace_id: "trace-abc123",
  run_id: "run-abc123",
  schema_version: "0.1",
  steps: Array.from({ length: 5 }, (_, i) => ({
    state_hash: `sha256:${"0".repeat(63)}${i}`,
    reward: i === 4 ? 1.0 : 0.0,
    done: i === 4,
    done_reason: i === 4 ? "max_steps" : "",
    latency_s: 0.5,
    action: { tool: "bash", command: `echo ${i}` },
    obs: { stdout: `out_${i}` },
    info: { step: i },
    judge: null,
    stdout: "",
    stderr: "",
  })),
  artifacts: {},
  cost: {},
  meta: { status: "done", score: 0.85 },
};

const FIXTURE_TRACE = { ...FIXTURE_RUN };

// ── Test helpers ──────────────────────────────────────────────────────────

async function seedRunsApi(page: import("@playwright/test").Page) {
  await page.route("**/api/runs/run-abc123", (r) =>
    r.fulfill({ json: FIXTURE_RUN, status: 200 })
  );
  await page.route("**/api/runs*", (r) =>
    r.fulfill({
      json: {
        items: [{ run_id: "run-abc123", status: "done", score: 0.85, trace_id: "trace-abc123" }],
        next_cursor: null,
      },
      status: 200,
    })
  );
}

async function seedTracesApi(page: import("@playwright/test").Page) {
  await page.route("**/api/traces/trace-abc123", (r) =>
    r.fulfill({ json: FIXTURE_TRACE, status: 200 })
  );
}

// ── Deep-link tests ───────────────────────────────────────────────────────

test.describe("deep-link stability", () => {
  test("run detail page loads by run_id URL", async ({ page }) => {
    await seedRunsApi(page);
    await page.goto("/runs/run-abc123");
    // Run ID appears in heading
    await expect(page.getByText("run-abc123")).toBeVisible({ timeout: 5000 });
  });

  test("trace link from run detail navigates to trace page", async ({ page }) => {
    await seedRunsApi(page);
    await seedTracesApi(page);
    await page.goto("/runs/run-abc123");
    const traceLink = page.getByRole("link", { name: /View Trace/i });
    await expect(traceLink).toBeVisible({ timeout: 5000 });
    const href = await traceLink.getAttribute("href");
    expect(href).toContain("trace-abc123");
  });

  test("compare link contains base+cand params", async ({ page }) => {
    await seedRunsApi(page);
    await page.goto("/runs/run-abc123");
    const compareLink = page.getByRole("link", { name: /Compare/i }).first();
    await expect(compareLink).toBeVisible({ timeout: 5000 });
    const href = await compareLink.getAttribute("href");
    expect(href).toContain("base=");
    expect(href).toContain("cand=");
  });

  test("trace page with step=2 param renders step panel", async ({ page }) => {
    await seedTracesApi(page);
    await page.goto("/traces/trace-abc123?step=2");
    // Step 2 should be selected; wait for content
    await expect(page.getByText("Step 2")).toBeVisible({ timeout: 5000 });
  });
});

// ── Copy contract tests ───────────────────────────────────────────────────

test.describe("copy actions", () => {
  test.beforeEach(async ({ context }) => {
    // Grant clipboard-write permission
    await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  });

  test("copy repro command button writes to clipboard", async ({ page }) => {
    await seedRunsApi(page);
    await page.goto("/runs/run-abc123");
    const copyBtn = page.getByRole("button", { name: /Copy/i }).first();
    await expect(copyBtn).toBeVisible({ timeout: 5000 });
    await copyBtn.click();
    const text = await page.evaluate(() => navigator.clipboard.readText());
    expect(text).toContain("trace-abc123");
    expect(text).toContain("--local");
  });
});
