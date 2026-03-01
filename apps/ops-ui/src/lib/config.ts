import { z } from "zod";

const EnvSchema = z.object({
  RUNS_API: z.string().url({ message: "RUNS_API must be a valid URL" }),
  RUNS_API_TOKEN: z.string().min(1, { message: "RUNS_API_TOKEN must not be empty" }),
  OTEL_EXPORTER_OTLP_ENDPOINT: z
    .string()
    .url()
    .default("http://localhost:4318"),
  OTEL_SERVICE_NAME: z.string().default("ops-ui"),
  /** Optional: if set, Grafana deep-links appear in nav + entity pages. */
  GRAFANA_URL: z.string().url().optional(),
});

export type Env = z.infer<typeof EnvSchema>;

function parseEnv(raw: Record<string, string | undefined> = process.env as Record<string, string | undefined>): Env {
  const result = EnvSchema.safeParse(raw);
  if (!result.success) {
    const errs = result.error.errors.map((e) => `${e.path.join(".")}: ${e.message}`).join("; ");
    throw new Error(`[config] Invalid environment: ${errs}`);
  }
  return result.data;
}

// Lazy singleton — fails fast on first access; server-only.
let _cfg: Env | undefined;
export function getCfg(): Env {
  if (!_cfg) _cfg = parseEnv();
  return _cfg;
}

// Exported for testing
export { parseEnv };
