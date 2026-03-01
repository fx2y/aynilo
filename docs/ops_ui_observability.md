# Ops UI Observability

## Local LGTM Stack (Loki + Grafana + Tempo + Mimir)

**Prerequisites**: Docker

```bash
./ops/otel/run-lgtm.sh
# Grafana: http://localhost:3001 (admin/admin)
# OTLP HTTP: http://localhost:4318
# OTLP gRPC: http://localhost:4317
```

Set env before starting ops-ui:
```bash
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
export NEXT_PUBLIC_GRAFANA_URL=http://localhost:3001
```

## Dashboards

Import from `ops/grafana/`:
- `throughput.json` — runs/min, token throughput, latency p50/p95
- `failure_taxonomy.json` — failure breakdown by `judge_type` + `reason`
- `judge_variance.json` — judge score distribution and drift

Import via Grafana UI: **Dashboards → Import → Upload JSON**.

## Grafana Deep-Links in UI

When `NEXT_PUBLIC_GRAFANA_URL` is set:
- Nav bar shows **Throughput ↗**, **Failures ↗**, **Variance ↗** links
- Run detail page shows **Logs (Loki) ↗** and **Trace (Tempo) ↗** buttons
  scoped to `run_id` / `trace_id`

## Correlation Fields

All spans/logs emitted with:
- `run_id` — from `RunSpec.run_id`
- `trace_id` — from `TraceSpec.trace_id`
- `route` — handler path (e.g. `api.runs`, `api.compare`)

## Perf Benchmarks

```bash
pnpm -C apps/ops-ui exec node tools/ui/perf_trace.mjs --runs 10000 --steps 5000
```

Results written to `apps/ops-ui/tests/perf/results/`.
