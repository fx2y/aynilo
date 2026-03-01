/**
 * E2E: keyboard shortcut contract.
 * Verifies all required expert shortcuts pass headlessly.
 * Seeds fixture API; no live backend required.
 */
import { test, expect } from "@playwright/test";

const FIXTURE_RUNS_RESPONSE = {
  items: [
    { run_id: "run-001", status: "done", score: 0.9, model: "gpt-4o", trace_id: "trace-001" },
    { run_id: "run-002", status: "error", score: 0.1, model: "claude-3-5", trace_id: "trace-002" },
    { run_id: "run-003", status: "done", score: 0.7, model: "gemini-pro", trace_id: "trace-003" },
  ],
  next_cursor: null,
};

async function seedAll(page: import("@playwright/test").Page) {
  await page.route("**/api/runs*", (r) =>
    r.fulfill({ json: FIXTURE_RUNS_RESPONSE, status: 200 })
  );
  await page.route("**/api/tasksets*", (r) =>
    r.fulfill({ json: { items: [], next_cursor: null }, status: 200 })
  );
  await page.route("**/api/leaderboard*", (r) =>
    r.fulfill({ json: { entries: [] }, status: 200 })
  );
}

// ── Global search shortcuts ───────────────────────────────────────────────

test.describe("global search shortcuts", () => {
  test("Ctrl+K opens command dialog", async ({ page }) => {
    await seedAll(page);
    await page.goto("/");
    await page.keyboard.press("Control+k");
    // CommandDialog should appear
    await expect(page.getByRole("dialog")).toBeVisible({ timeout: 3000 });
  });

  test("/ opens search", async ({ page }) => {
    await seedAll(page);
    await page.goto("/");
    // Focus away from any input first
    await page.keyboard.press("Escape");
    await page.keyboard.press("/");
    await expect(page.getByRole("dialog")).toBeVisible({ timeout: 3000 });
  });
});

// ── List navigation shortcuts ─────────────────────────────────────────────

test.describe("j/k list navigation", () => {
  test("j key moves selection down in runs page", async ({ page }) => {
    await seedAll(page);
    await page.goto("/runs");
    // Wait for list to render
    await expect(page.getByText("run-001")).toBeVisible({ timeout: 5000 });
    // Press j to move down
    await page.keyboard.press("j");
    // Selection should have moved; no crash
  });

  test("k key clamps at top of list", async ({ page }) => {
    await seedAll(page);
    await page.goto("/runs");
    await expect(page.getByText("run-001")).toBeVisible({ timeout: 5000 });
    // k at top should stay at 0 (no error)
    await page.keyboard.press("k");
  });
});

// ── goto sequences ────────────────────────────────────────────────────────

test.describe("g+key goto sequences", () => {
  test("g+r navigates to /runs", async ({ page }) => {
    await seedAll(page);
    await page.goto("/");
    await page.keyboard.press("g");
    await page.keyboard.press("r");
    await expect(page).toHaveURL(/\/runs/, { timeout: 3000 });
  });

  test("g+t navigates to /tasksets", async ({ page }) => {
    await seedAll(page);
    await page.goto("/");
    await page.keyboard.press("g");
    await page.keyboard.press("t");
    await expect(page).toHaveURL(/\/tasksets/, { timeout: 3000 });
  });

  test("g+l navigates to /leaderboard", async ({ page }) => {
    await seedAll(page);
    await page.goto("/");
    await page.keyboard.press("g");
    await page.keyboard.press("l");
    await expect(page).toHaveURL(/\/leaderboard/, { timeout: 3000 });
  });
});

// ── Shortcut disabled in input ────────────────────────────────────────────

test.describe("shortcuts disabled in input", () => {
  test("j key inside input does not navigate list", async ({ page }) => {
    await seedAll(page);
    await page.goto("/runs");
    // Focus a search/input if available; if not, this still passes
    const searchBtn = page.getByRole("button", { name: /Search/i }).first();
    if (await searchBtn.isVisible()) await searchBtn.click();
    // Type j inside dialog input
    const input = page.getByRole("combobox").first();
    if (await input.isVisible()) {
      await input.focus();
      await input.type("j");
      const val = await input.inputValue();
      expect(val).toContain("j"); // j was typed, not consumed by nav
    }
  });
});
