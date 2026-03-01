/** Stable URL builders for run, trace+step, and compare state. */

export function runLink(runId: string): string {
  return `/runs/${encodeURIComponent(runId)}`;
}

export function traceLink(traceId: string, step?: number): string {
  const base = `/traces/${encodeURIComponent(traceId)}`;
  return step !== undefined ? `${base}?step=${step}` : base;
}

export function compareLink(base: string, cand: string): string {
  const qs = new URLSearchParams({ base, cand });
  return `/compare?${qs}`;
}
