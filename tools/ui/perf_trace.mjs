#!/usr/bin/env node
/**
 * tools/ui/perf_trace.mjs — Synthetic fixture generator + perf benchmark.
 * Generates N runs + M-step traces as in-memory JSON, measures serialization
 * + virtual-list render budgets.
 *
 * Usage: node tools/ui/perf_trace.mjs [--runs N] [--steps M] [--out DIR]
 */
import { writeFileSync, mkdirSync } from "node:fs";
import { performance } from "node:perf_hooks";
import path from "node:path";

const args = process.argv.slice(2);
const get = (flag, def) => {
  const i = args.indexOf(flag);
  return i !== -1 ? args[i + 1] : def;
};

const N_RUNS = parseInt(get("--runs", "10000"), 10);
const N_STEPS = parseInt(get("--steps", "5000"), 10);
const OUT_DIR = get("--out", "apps/ops-ui/tests/perf/results");

mkdirSync(OUT_DIR, { recursive: true });

// ── Fixture generators ────────────────────────────────────────────────────

function makeRun(i) {
  return {
    run_id: `run-${i.toString().padStart(6, "0")}`,
    status: i % 7 === 0 ? "error" : "done",
    model: ["gpt-4o", "claude-3-5", "gemini-pro"][i % 3],
    dataset: `ds-${i % 10}`,
    agent: `agent-${i % 5}`,
    score: Math.random(),
    cost_usd: Math.random() * 2,
    latency_s: Math.random() * 60,
    ts: new Date(Date.now() - i * 60_000).toISOString(),
    trace_id: `trace-${i.toString().padStart(6, "0")}`,
  };
}

function makeStep(i) {
  return {
    state_hash: `sha256:${i.toString(16).padStart(64, "0")}`,
    reward: i === N_STEPS - 1 ? 1.0 : 0.0,
    done: i === N_STEPS - 1,
    done_reason: i === N_STEPS - 1 ? "max_steps" : "",
    latency_s: Math.random() * 2,
    action: { tool: "bash", command: `echo step_${i}` },
    obs: { stdout: `output_${i}`, stderr: "" },
    info: { step: i },
    judge: null,
    stdout: `step ${i} output`,
    stderr: "",
  };
}

// ── Benchmark ─────────────────────────────────────────────────────────────

console.log(`Generating ${N_RUNS} runs...`);
const t0 = performance.now();
const runs = Array.from({ length: N_RUNS }, (_, i) => makeRun(i));
const runGenMs = performance.now() - t0;

console.log(`Serializing runs...`);
const t1 = performance.now();
const runsJson = JSON.stringify({ items: runs, next_cursor: null, total: N_RUNS });
const runSerMs = performance.now() - t1;

console.log(`Generating ${N_STEPS} trace steps...`);
const t2 = performance.now();
const steps = Array.from({ length: N_STEPS }, (_, i) => makeStep(i));
const stepGenMs = performance.now() - t2;

console.log(`Serializing trace...`);
const t3 = performance.now();
const traceJson = JSON.stringify({
  trace_id: "trace-perf-fixture",
  run_id: "run-perf-fixture",
  schema_version: "0.1",
  steps,
  artifacts: {},
  cost: {},
  meta: {},
});
const traceSerMs = performance.now() - t3;

// ── Thresholds ────────────────────────────────────────────────────────────

const THRESHOLDS = {
  runGenMs: 2000,    // 10k runs generated in < 2s
  runSerMs: 500,     // serialized in < 500ms
  stepGenMs: 1000,   // 5k steps in < 1s
  traceSerMs: 500,   // trace serialized in < 500ms
};

const results = {
  ts: new Date().toISOString(),
  n_runs: N_RUNS,
  n_steps: N_STEPS,
  runGenMs: Math.round(runGenMs),
  runSerMs: Math.round(runSerMs),
  stepGenMs: Math.round(stepGenMs),
  traceSerMs: Math.round(traceSerMs),
  runsSizeKB: Math.round(runsJson.length / 1024),
  traceSizeKB: Math.round(traceJson.length / 1024),
  thresholds: THRESHOLDS,
  passed: true,
};

// ── Check thresholds ───────────────────────────────────────────────────────

let failed = false;
for (const [key, limit] of Object.entries(THRESHOLDS)) {
  const actual = results[key];
  const ok = actual <= limit;
  console.log(`  ${ok ? "✓" : "✗"} ${key}: ${actual}ms (limit ${limit}ms)`);
  if (!ok) { failed = true; results.passed = false; }
}

// ── Write fixtures ────────────────────────────────────────────────────────

const fixtureDir = path.join(OUT_DIR, "..", "fixtures");
mkdirSync(fixtureDir, { recursive: true });
writeFileSync(path.join(fixtureDir, "runs-10k.json"), runsJson);
writeFileSync(path.join(fixtureDir, "trace-5k.json"), traceJson);

// ── Write results ─────────────────────────────────────────────────────────

const resultPath = path.join(OUT_DIR, "perf-latest.json");
writeFileSync(resultPath, JSON.stringify(results, null, 2));
console.log(`\nResults written to ${resultPath}`);

if (failed) {
  console.error("FAIL: perf thresholds exceeded");
  process.exit(1);
} else {
  console.log("PASS: all thresholds met");
}
