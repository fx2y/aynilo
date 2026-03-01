import { z } from "zod";

// ── Shared primitives ──────────────────────────────────────────────────────

export const BudgetSpec = z.object({
  max_cost_usd: z.number().default(0),
  max_steps: z.number().int().default(0),
  max_tokens: z.number().int().default(0),
});

// ── EvalReport ─────────────────────────────────────────────────────────────

export const EvalReportSchema = z.object({
  score: z.number().min(0).max(1),
  cost_usd: z.number().min(0).default(0),
  latency_s: z.number().min(0).default(0),
  score_per_dollar: z.number().min(0).default(0),
  score_per_sec: z.number().min(0).default(0),
  advantage_ratio: z.number().default(-1.0),
  model: z.string().default(""),
  rollout_count: z.number().int().default(0),
  config_hash: z.string().default(""),
  env_hash: z.string().default(""),
  ts: z.string().default(""),
});
export type EvalReport = z.infer<typeof EvalReportSchema>;

// ── RunSpec ────────────────────────────────────────────────────────────────

export const RunSpecSchema = z.object({
  run_id: z.string(),
  schema_version: z.string().default("0.1"),
  provider: z.enum(["local", "modal"]).default("local"),
  seed: z.number().int().default(0),
  trace_mode: z.string().default(""),
  budget: BudgetSpec.optional(),
  task_ids: z.array(z.string()).default([]),
  include_tags: z.array(z.string()).default([]),
  exclude_tags: z.array(z.string()).default([]),
});
export type RunSpec = z.infer<typeof RunSpecSchema>;

// ── RunListItem (lightweight list view row) ────────────────────────────────

export const RunListItemSchema = z.object({
  run_id: z.string(),
  status: z.string().default(""),
  model: z.string().optional(),
  dataset: z.string().optional(),
  agent: z.string().optional(),
  score: z.number().optional(),
  cost_usd: z.number().optional(),
  latency_s: z.number().optional(),
  ts: z.string().optional(),
  trace_id: z.string().optional(),
});
export type RunListItem = z.infer<typeof RunListItemSchema>;

export const RunListResponseSchema = z.object({
  items: z.array(RunListItemSchema),
  next_cursor: z.string().nullable(),
  total: z.number().optional(),
});
export type RunListResponse = z.infer<typeof RunListResponseSchema>;

// ── TraceSpec (summary for list; steps are paginated separately) ───────────

export const StepSchema = z.object({
  state_hash: z.string(),
  reward: z.number().default(0),
  done: z.boolean().default(false),
  done_reason: z.string().default(""),
  latency_s: z.number().default(0),
  action: z.record(z.unknown()).default({}),
  obs: z.record(z.unknown()).default({}),
  info: z.record(z.unknown()).default({}),
  judge: z.record(z.unknown()).nullable().default(null),
  stdout: z.string().default(""),
  stderr: z.string().default(""),
});
export type Step = z.infer<typeof StepSchema>;

export const TraceSpecSchema = z.object({
  trace_id: z.string(),
  run_id: z.string(),
  schema_version: z.string().default("0.1"),
  steps: z.array(StepSchema).default([]),
  artifacts: z.record(z.unknown()).default({}),
  cost: z.record(z.unknown()).default({}),
  meta: z.record(z.unknown()).default({}),
});
export type TraceSpec = z.infer<typeof TraceSpecSchema>;

// ── TaskSetSpec ────────────────────────────────────────────────────────────

export const TaskSetSpecSchema = z.object({
  taskset_id: z.string(),
  name: z.string(),
  schema_version: z.string().default("0.1"),
  dataset_ref: z.string().default(""),
  include: z.array(z.string()).default([]),
  exclude: z.array(z.string()).default([]),
  budgets: z.record(BudgetSpec).default({}),
  params: z.record(z.unknown()).default({}),
});
export type TaskSetSpec = z.infer<typeof TaskSetSpecSchema>;

export const TaskSetListResponseSchema = z.object({
  items: z.array(TaskSetSpecSchema),
  next_cursor: z.string().nullable(),
  total: z.number().optional(),
});
export type TaskSetListResponse = z.infer<typeof TaskSetListResponseSchema>;

// ── Compare ────────────────────────────────────────────────────────────────

export const CompareTaskDeltaSchema = z.object({
  task_id: z.string(),
  base_status: z.string(),
  cand_status: z.string(),
  base_score: z.number().optional(),
  cand_score: z.number().optional(),
  delta_score: z.number().optional(),
  base_cost_usd: z.number().optional(),
  cand_cost_usd: z.number().optional(),
  changed: z.boolean().default(false),
});
export type CompareTaskDelta = z.infer<typeof CompareTaskDeltaSchema>;

export const CompareResponseSchema = z.object({
  base_run_id: z.string(),
  cand_run_id: z.string(),
  delta_score: z.number(),
  delta_cost_usd: z.number().optional(),
  tasks: z.array(CompareTaskDeltaSchema).default([]),
  summary: z.record(z.unknown()).default({}),
});
export type CompareResponse = z.infer<typeof CompareResponseSchema>;

// ── Leaderboard ────────────────────────────────────────────────────────────

export const LeaderboardEntrySchema = z.object({
  run_id: z.string(),
  model: z.string().default(""),
  dataset: z.string().optional(),
  score: z.number(),
  cost_usd: z.number().default(0),
  latency_s: z.number().default(0),
  score_per_dollar: z.number().default(0),
  score_per_sec: z.number().default(0),
  ts: z.string().optional(),
});
export type LeaderboardEntry = z.infer<typeof LeaderboardEntrySchema>;

export const LeaderboardResponseSchema = z.object({
  items: z.array(LeaderboardEntrySchema),
  dataset: z.string().optional(),
});
export type LeaderboardResponse = z.infer<typeof LeaderboardResponseSchema>;

// ── Query param schemas ────────────────────────────────────────────────────

export const RunsQuerySchema = z.object({
  dataset: z.string().optional(),
  agent: z.string().optional(),
  model: z.string().optional(),
  status: z.enum(["pending", "running", "done", "error", "cancelled"]).optional(),
  cursor: z.string().optional(),
  limit: z.coerce.number().int().min(1).max(200).default(50),
  sort: z.enum(["asc", "desc"]).default("desc"),
});
export type RunsQuery = z.infer<typeof RunsQuerySchema>;

export const CompareQuerySchema = z.object({
  base: z.string().min(1),
  cand: z.string().min(1),
  changed_only: z.coerce.boolean().default(true),
});
export type CompareQuery = z.infer<typeof CompareQuerySchema>;

export const LeaderboardQuerySchema = z.object({
  dataset: z.string().optional(),
  limit: z.coerce.number().int().min(1).max(500).default(100),
  sort_by: z.enum(["score", "score_per_dollar", "score_per_sec"]).default("score"),
});
export type LeaderboardQuery = z.infer<typeof LeaderboardQuerySchema>;
