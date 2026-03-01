/**
 * AUTO-GENERATED — do not edit. Re-run `pnpm gen:schema` to regenerate.
 * Source: schemas/*.json
 */
/* eslint-disable */

export namespace EvalReportNS {
  export type AdvantageRatio = number;
  export type ConfigHash = string;
  export type CostUsd = number;
  export type EnvHash = string;
  export type LatencyS = number;
  export type Model = string;
  export type RolloutCount = number;
  export type Score = number;
  export type ScorePerDollar = number;
  export type ScorePerSec = number;
  export type Ts = string;

  /**
   * Eval report: score + economics + provenance hashes.
   */
  export interface EvalReport {
    advantage_ratio?: AdvantageRatio;
    config_hash?: ConfigHash;
    cost_usd?: CostUsd;
    env_hash?: EnvHash;
    latency_s?: LatencyS;
    model: Model;
    rollout_count?: RolloutCount;
    score: Score;
    score_per_dollar?: ScorePerDollar;
    score_per_sec?: ScorePerSec;
    ts?: Ts;
  }

}

export namespace RunSpecNS {
  /**
   * 0.0 = unlimited
   */
  export type MaxCostUsd = number;
  /**
   * 0 = unlimited
   */
  export type MaxSteps = number;
  /**
   * 0 = unlimited
   */
  export type MaxTokens = number;
  export type ExcludeTags = string[];
  export type IncludeTags = string[];
  export type Provider = "local" | "modal";
  export type RunId = string;
  export type SchemaVersion = "0.1";
  export type Seed = number;
  export type TaskIds = string[];
  export type TraceMode = "full" | "compact" | "none";

  export interface RunSpec {
    budget?: BudgetSpec;
    exclude_tags?: ExcludeTags;
    include_tags?: IncludeTags;
    provider?: Provider;
    run_id?: RunId;
    schema_version?: SchemaVersion;
    seed?: Seed;
    task_ids?: TaskIds;
    trace_mode?: TraceMode;
  }
  export interface BudgetSpec {
    max_cost_usd?: MaxCostUsd;
    max_steps?: MaxSteps;
    max_tokens?: MaxTokens;
  }

}

export namespace TraceSpecNS {
  export type Artifacts = string[];
  export type Provider = string;
  export type RunId = string;
  export type SandboxId = string | null;
  export type RunId1 = string;
  export type SchemaVersion = "0.1";
  export type Done = boolean;
  export type DoneReason = string;
  export type Judge = {
    [k: string]: any;
  } | null;
  export type LatencyS = number;
  export type Reward = number;
  export type StateHash = string;
  export type Stderr = string;
  export type Stdout = string;
  export type T = number;
  export type TokensIn = number;
  export type TokensOut = number;
  export type Tool = {
    [k: string]: any;
  } | null;
  export type Steps = Step[];
  export type TraceId = string;

  export interface TraceSpec {
    artifacts?: Artifacts;
    cost?: Cost;
    meta?: TraceMeta;
    run_id: RunId1;
    schema_version?: SchemaVersion;
    steps?: Steps;
    trace_id?: TraceId;
  }
  export interface Cost {
    [k: string]: number;
  }
  export interface TraceMeta {
    extra?: Extra;
    provider?: Provider;
    run_id?: RunId;
    sandbox_id?: SandboxId;
  }
  export interface Extra {
    [k: string]: string;
  }
  /**
   * Append-only step; opaque action/tool payloads at edges only.
   */
  export interface Step {
    action: Action;
    done?: Done;
    done_reason?: DoneReason;
    info?: Info;
    judge?: Judge;
    latency_s?: LatencyS;
    obs?: Obs;
    reward?: Reward;
    state_hash: StateHash;
    stderr?: Stderr;
    stdout?: Stdout;
    t: T;
    tokens_in?: TokensIn;
    tokens_out?: TokensOut;
    tool?: Tool;
  }
  export interface Action {
    [k: string]: any;
  }
  export interface Info {
    [k: string]: any;
  }
  export interface Obs {
    [k: string]: any;
  }

}

export namespace TaskSetSpecNS {
  /**
   * 0.0 = unlimited
   */
  export type MaxCostUsd = number;
  /**
   * 0 = unlimited
   */
  export type MaxSteps = number;
  /**
   * 0 = unlimited
   */
  export type MaxTokens = number;
  export type DatasetRef = string;
  export type Exclude = string[];
  export type Include = string[];
  export type Name = string;
  /**
   * Parallel tasks; min 1
   */
  export type Concurrency = number;
  /**
   * 0 = unlimited
   */
  export type MaxTasks = number;
  /**
   * @minItems 1
   */
  export type Seeds = number[];
  export type SchemaVersion = "0.1";
  export type TasksetId = string;

  export interface TaskSetSpec {
    budgets?: BudgetSpec;
    dataset_ref: DatasetRef;
    exclude?: Exclude;
    include?: Include;
    name: Name;
    params?: TaskSetParams;
    schema_version?: SchemaVersion;
    taskset_id?: TasksetId;
  }
  export interface BudgetSpec {
    max_cost_usd?: MaxCostUsd;
    max_steps?: MaxSteps;
    max_tokens?: MaxTokens;
  }
  /**
   * Expansion matrix: seeds, task cap, parallelism.
   */
  export interface TaskSetParams {
    concurrency?: Concurrency;
    max_tasks?: MaxTasks;
    seeds?: Seeds;
  }

}

export namespace TaskSpecNS {
  export type Cmd = string[];
  export type Image = string;
  export type Name = string;
  export type Sha256 = string;
  export type SizeBytes = number;
  export type Inputs = ArtifactRef[];
  export type Dst = string;
  export type ReadOnly = boolean;
  export type Src = string;
  export type Mounts = MountSpec[];
  export type Name1 = string;
  export type Outputs = string[];
  /**
   * CPU units; must be positive
   */
  export type Cpu = number;
  /**
   * GPU count; 0 = no GPU
   */
  export type Gpu = number;
  /**
   * Memory in MiB; must be positive
   */
  export type MemoryMb = number;
  export type SchemaVersion = "0.1";
  export type TaskId = string;
  export type TimeoutS = number;
  export type Version = string;

  export interface TaskSpec {
    cmd: Cmd;
    env?: Env;
    image: Image;
    inputs?: Inputs;
    mounts?: Mounts;
    name: Name1;
    outputs?: Outputs;
    resources?: ResourceSpec;
    schema_version?: SchemaVersion;
    task_id?: TaskId;
    timeout_s?: TimeoutS;
    version: Version;
  }
  export interface Env {
    [k: string]: string;
  }
  export interface ArtifactRef {
    name: Name;
    sha256: Sha256;
    size_bytes?: SizeBytes;
  }
  export interface MountSpec {
    dst: Dst;
    read_only?: ReadOnly;
    src: Src;
  }
  export interface ResourceSpec {
    cpu?: Cpu;
    gpu?: Gpu;
    memory_mb?: MemoryMb;
  }

}

export namespace ResultSpecNS {
  export type ArtifactRefs = string[];
  export type Error = string;
  export type ExitCode = number;
  export type RunId = string;
  export type SchemaVersion = "0.1";
  /**
   * Canonical run/step outcome statuses.
   */
  export type RunStatus = "success" | "failure" | "timeout" | "error" | "cancelled";
  export type TaskId = string;
  export type TraceId = string;

  export interface ResultSpec {
    artifact_refs?: ArtifactRefs;
    error?: Error;
    exit_code: ExitCode;
    metrics?: Metrics;
    run_id: RunId;
    schema_version?: SchemaVersion;
    status: RunStatus;
    task_id: TaskId;
    trace_id?: TraceId;
    verdict?: Verdict;
  }
  export interface Metrics {
    [k: string]: number;
  }
  export interface Verdict {
    [k: string]: any;
  }

}

export namespace JudgeSpecNS {
  export type JudgeId = string;
  export type Model = string;
  export type N = number;
  export type RubricId = string;
  export type JudgeMode = "deterministic" | "llm";
  export type SchemaVersion = "0.1";

  /**
   * Global judge configuration: mode + mode-specific subconfig.
   */
  export interface JudgeSpec {
    deterministic?: DeterministicJudgeConfig;
    judge_id?: JudgeId;
    llm?: LLMJudgeConfig | null;
    mode?: JudgeMode;
    schema_version?: SchemaVersion;
  }
  /**
   * Config for deterministic judge: exit code is truth; no tunable knobs.
   */
  export interface DeterministicJudgeConfig {}
  /**
   * Config for LLM judge: pinned model + rubric + self-consistency budget.
   */
  export interface LLMJudgeConfig {
    model: Model;
    n?: N;
    rubric_id: RubricId;
  }

}

export namespace RolloutEpisodeNS {
  export type DoneReason = ("ok" | "max_turns" | "max_tokens" | "timeout" | "error") | null;
  export type EpisodeId = string;
  export type ExId = string;
  export type FinalReward = number;
  export type ParentEpisodeId = string;
  export type SchemaVersion = "0.1";
  export type Done = boolean;
  export type DoneReason1 = ("ok" | "max_turns" | "max_tokens" | "timeout" | "error") | null;
  export type Reward = number;
  export type T = number;
  export type Steps = RolloutStep[];

  /**
   * Complete rollout episode; branches as separate episodes with parent pointer.
   */
  export interface RolloutEpisode {
    done_reason?: DoneReason;
    episode_id?: EpisodeId;
    ex_id: ExId;
    final_reward?: FinalReward;
    info?: Info;
    parent_episode_id?: ParentEpisodeId;
    schema_version?: SchemaVersion;
    steps?: Steps;
  }
  export interface Info {
    [k: string]: any;
  }
  /**
   * Single env step: obs/act/reward/done/info.
   */
  export interface RolloutStep {
    act?: Act;
    done?: Done;
    done_reason?: DoneReason1;
    info?: Info1;
    obs?: Obs;
    reward?: Reward;
    t: T;
  }
  export interface Act {
    [k: string]: any;
  }
  export interface Info1 {
    [k: string]: any;
  }
  export interface Obs {
    [k: string]: any;
  }

}
