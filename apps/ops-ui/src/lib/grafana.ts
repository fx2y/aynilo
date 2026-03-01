/**
 * Grafana deep-link builders.
 * Consume canonical entity IDs; no freeform query assembly in UI.
 * All URLs encode via encodeURIComponent to prevent injection.
 */

function grafanaBase(): string {
  return process.env.NEXT_PUBLIC_GRAFANA_URL ?? "http://localhost:3001";
}

/** Loki log explorer URL scoped to a run_id label. */
export function buildLokiUrl(runId: string, base = grafanaBase()): string {
  const query = `{run_id="${runId}"}`;
  const left = JSON.stringify({ datasource: "loki", queries: [{ expr: query, refId: "A" }], range: { from: "now-1h", to: "now" } });
  return `${base}/explore?left=${encodeURIComponent(left)}`;
}

/** Tempo trace explorer URL scoped to a trace_id. */
export function buildTempoUrl(traceId: string, base = grafanaBase()): string {
  const left = JSON.stringify({ datasource: "tempo", queries: [{ query: traceId, queryType: "traceId", refId: "A" }] });
  return `${base}/explore?left=${encodeURIComponent(left)}`;
}

/** Dashboard URL by uid slug. */
export function buildDashboardUrl(uid: string, base = grafanaBase()): string {
  return `${base}/d/${encodeURIComponent(uid)}`;
}
