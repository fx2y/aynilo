/**
 * Lightweight OTel span/log facade.
 * Wraps fetch spans + structured log emission without importing the full
 * @opentelemetry SDK at edge (which may not be available).
 * Actual OTLP export wired via NEXT_RUNTIME instrumentation.ts if needed.
 *
 * Design: zero-infra fallback (console.error) so all paths are total.
 */

export interface Span {
  setAttribute(key: string, value: string | number | boolean): void;
  setStatus(code: "ok" | "error", message?: string): void;
  end(): void;
}

/** No-op span used when OTel SDK is unavailable. */
class NoopSpan implements Span {
  setAttribute() {}
  setStatus() {}
  end() {}
}

/** Active OTel tracer (injected at runtime if SDK present, else undefined). */
function resolveTracer(): { startSpan(name: string): Span } | undefined {
  try {
    // eslint-disable-next-line @typescript-eslint/no-require-imports, @typescript-eslint/no-explicit-any
    const api = require("@opentelemetry/api") as any;
    return api?.trace?.getTracer?.("ops-ui") as { startSpan(name: string): Span } | undefined;
  } catch {
    return undefined;
  }
}

/**
 * Start an OTel span.
 * Always returns a valid Span (NoopSpan if SDK absent).
 */
export function startSpan(name: string): Span {
  const tracer = resolveTracer();
  if (!tracer) return new NoopSpan();
  try {
    return tracer.startSpan(name) as unknown as Span;
  } catch {
    return new NoopSpan();
  }
}

export interface LogFields {
  route?: string;
  run_id?: string;
  trace_id?: string;
  error?: string;
  status?: number;
  [key: string]: string | number | boolean | undefined;
}

/** Structured JSON log to stderr. Used in route handlers. */
export function log(level: "info" | "warn" | "error", msg: string, fields: LogFields = {}): void {
  const entry = { level, msg, ts: new Date().toISOString(), ...fields };
  if (level === "error") {
    console.error(JSON.stringify(entry));
  } else {
    console.log(JSON.stringify(entry));
  }
}

/**
 * Wrap an async handler with a span + structured log.
 * On throw: logs error + rethrows; span status set to error.
 */
export async function withSpan<T>(
  name: string,
  attrs: LogFields,
  fn: (span: Span) => Promise<T>
): Promise<T> {
  const span = startSpan(name);
  for (const [k, v] of Object.entries(attrs)) {
    if (v !== undefined) span.setAttribute(k, v as string | number | boolean);
  }
  try {
    const result = await fn(span);
    span.setStatus("ok");
    span.end();
    return result;
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err);
    span.setStatus("error", msg);
    span.end();
    log("error", msg, { ...attrs, error: msg });
    throw err;
  }
}
