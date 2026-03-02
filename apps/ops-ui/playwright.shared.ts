import { devices, type PlaywrightTestConfig } from "@playwright/test";

export const E2E_BASE_URL = process.env.E2E_BASE_URL ?? "http://localhost:3000";

type E2EMode = "fixture" | "live";

function resolveRunsApi(mode: E2EMode): string {
  if (mode === "live") {
    return process.env.C6_LIVE_RUNS_API ?? process.env.RUNS_API ?? "http://127.0.0.1:9";
  }
  return process.env.RUNS_API ?? "http://127.0.0.1:9";
}

function resolveRunsApiToken(mode: E2EMode): string {
  if (mode === "live") {
    return process.env.C6_LIVE_RUNS_API_TOKEN ?? process.env.RUNS_API_TOKEN ?? "dummy";
  }
  return process.env.RUNS_API_TOKEN ?? "dummy";
}

function resolveGrafanaUrl(): string | undefined {
  return process.env.C6_LIVE_GRAFANA_URL ?? process.env.NEXT_PUBLIC_GRAFANA_URL;
}

export function e2eWebServerCommand(mode: E2EMode): string {
  const env = [
    `RUNS_API=${resolveRunsApi(mode)}`,
    `RUNS_API_TOKEN=${resolveRunsApiToken(mode)}`,
  ];
  const grafanaUrl = resolveGrafanaUrl();
  if (grafanaUrl) {
    env.push(`NEXT_PUBLIC_GRAFANA_URL=${grafanaUrl}`);
  }
  return `${env.join(" ")} pnpm dev`;
}

export function basePlaywrightConfig(
  testDir: string,
  mode: E2EMode
): PlaywrightTestConfig {
  return {
    testDir,
    fullyParallel: true,
    forbidOnly: !!process.env.CI,
    retries: process.env.CI ? 1 : 0,
    workers: process.env.CI ? 2 : undefined,
    reporter: process.env.CI ? "github" : "list",
    use: {
      baseURL: E2E_BASE_URL,
      trace: "on-first-retry",
    },
    webServer: {
      command: e2eWebServerCommand(mode),
      url: E2E_BASE_URL,
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
    projects: [
      {
        name: "chromium",
        use: { ...devices["Desktop Chrome"] },
      },
    ],
  };
}
