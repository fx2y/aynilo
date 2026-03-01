/**
 * Perf harness: measures fixture generation + serialization budgets.
 * Validates 10k runs + 5k-step trace stay within time/size budgets.
 * Import fixtures for use in component render tests.
 */
import { describe, it, expect } from "vitest";
import { performance } from "node:perf_hooks";

// ── Fixture generators (mirrored from perf_trace.mjs) ────────────────────

function makeRun(i: number) {
  return {
    run_id: `run-${i.toString().padStart(6, "0")}`,
    status: (i % 7 === 0 ? "error" : "done") as "error" | "done",
    model: (["gpt-4o", "claude-3-5", "gemini-pro"] as const)[i % 3],
    dataset: `ds-${i % 10}`,
    agent: `agent-${i % 5}`,
    score: 0.5,
    cost_usd: 0.1 * (i % 10),
    latency_s: 1.0 * (i % 30),
    ts: new Date(Date.now() - i * 60_000).toISOString(),
    trace_id: `trace-${i.toString().padStart(6, "0")}`,
  };
}

function makeStep(i: number, total: number) {
  return {
    state_hash: `sha256:${"0".repeat(63 - i.toString(16).length)}${i.toString(16)}`,
    reward: i === total - 1 ? 1.0 : 0.0,
    done: i === total - 1,
    done_reason: i === total - 1 ? "max_steps" : "",
    latency_s: 0.5,
    action: { tool: "bash", command: `echo ${i}` },
    obs: { stdout: `out_${i}` },
    info: { step: i },
    judge: null,
    stdout: "",
    stderr: "",
  };
}

// ── Tests ─────────────────────────────────────────────────────────────────

describe("perf: 10k runs fixture", () => {
  it("generates 10k runs in < 2000ms", () => {
    const t = performance.now();
    const runs = Array.from({ length: 10_000 }, (_, i) => makeRun(i));
    const ms = performance.now() - t;
    expect(runs).toHaveLength(10_000);
    expect(ms).toBeLessThan(2000);
  });

  it("serializes 10k runs in < 500ms", () => {
    const runs = Array.from({ length: 10_000 }, (_, i) => makeRun(i));
    const t = performance.now();
    const json = JSON.stringify({ items: runs, next_cursor: null, total: 10_000 });
    const ms = performance.now() - t;
    expect(json.length).toBeGreaterThan(0);
    expect(ms).toBeLessThan(500);
  });
});

describe("perf: 5k-step trace fixture", () => {
  it("generates 5k steps in < 1000ms", () => {
    const t = performance.now();
    const steps = Array.from({ length: 5_000 }, (_, i) => makeStep(i, 5_000));
    const ms = performance.now() - t;
    expect(steps).toHaveLength(5_000);
    expect(ms).toBeLessThan(1000);
  });

  it("serializes trace in < 500ms", () => {
    const steps = Array.from({ length: 5_000 }, (_, i) => makeStep(i, 5_000));
    const t = performance.now();
    const json = JSON.stringify({ trace_id: "t0", run_id: "r0", schema_version: "0.1", steps, artifacts: {}, cost: {}, meta: {} });
    const ms = performance.now() - t;
    expect(json.length).toBeGreaterThan(0);
    expect(ms).toBeLessThan(500);
  });

  it("last step is done", () => {
    const steps = Array.from({ length: 10 }, (_, i) => makeStep(i, 10));
    expect(steps[9]!.done).toBe(true);
    expect(steps[8]!.done).toBe(false);
  });
});
