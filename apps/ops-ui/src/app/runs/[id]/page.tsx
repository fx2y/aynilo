"use client";

import * as React from "react";
import { useParams, useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { api } from "@/lib/api/client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { traceLink, compareLink } from "@/lib/deeplink";
import { reproCmd } from "@/lib/repro";
import { copyToClipboard } from "@/lib/clipboard";
import { buildLokiUrl, buildTempoUrl } from "@/lib/grafana";

export const dynamic = "force-dynamic";

export default function RunDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [copied, setCopied] = React.useState(false);

  const { data: trace, isLoading, error } = useQuery({
    queryKey: ["run", id],
    queryFn: () => api.run(id),
    enabled: !!id,
  });

  async function handleCopyRepro() {
    if (!trace) return;
    const cmd = reproCmd(trace.trace_id);
    const ok = await copyToClipboard(cmd);
    if (ok) {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  }

  if (isLoading) return <p className="text-sm text-muted-foreground">Loading…</p>;
  if (error || !trace) return <p className="text-sm text-destructive">Run not found.</p>;

  const meta = trace.meta as Record<string, unknown>;
  const score = (meta?.score ?? trace.steps[trace.steps.length - 1]?.reward) as number | undefined;
  const status = (meta?.status ?? "unknown") as string;

  return (
    <div className="space-y-6 max-w-4xl">
      <div className="flex items-center gap-3">
        <Button variant="ghost" size="sm" onClick={() => router.back()}>← Back</Button>
        <h1 className="text-xl font-semibold font-mono">{trace.run_id}</h1>
        <Badge>{status}</Badge>
      </div>

      {/* Meta summary */}
      <section className="grid grid-cols-2 gap-4 sm:grid-cols-4 text-sm">
        {[
          ["Trace ID", <Link key="t" href={traceLink(trace.trace_id)} className="font-mono underline text-xs">{trace.trace_id}</Link>],
          ["Steps", trace.steps.length],
          ["Score", score !== undefined ? score.toFixed(3) : "—"],
          ["Schema", trace.schema_version],
        ].map(([label, val]) => (
          <div key={String(label)} className="rounded-md border p-3">
            <p className="text-xs text-muted-foreground">{label}</p>
            <p className="font-medium mt-0.5">{val}</p>
          </div>
        ))}
      </section>

      {/* Action links */}
      <section className="flex gap-3 flex-wrap">
        <Button asChild variant="outline" size="sm">
          <Link href={traceLink(trace.trace_id)}>View Trace →</Link>
        </Button>
        <Button asChild variant="outline" size="sm">
          <Link href={compareLink(trace.run_id, trace.run_id)}>Compare…</Link>
        </Button>
        {/* Grafana deep-links (copyable; open in new tab) */}
        <Button asChild variant="ghost" size="sm" className="text-xs text-muted-foreground">
          <a href={buildLokiUrl(trace.run_id)} target="_blank" rel="noopener noreferrer">
            Logs (Loki) ↗
          </a>
        </Button>
        <Button asChild variant="ghost" size="sm" className="text-xs text-muted-foreground">
          <a href={buildTempoUrl(trace.trace_id)} target="_blank" rel="noopener noreferrer">
            Trace (Tempo) ↗
          </a>
        </Button>
      </section>

      {/* Repro command */}
      <section className="space-y-1">
        <p className="text-xs text-muted-foreground font-medium">Repro command</p>
        <div className="flex items-center gap-2">
          <code className="flex-1 text-xs bg-muted px-3 py-2 rounded-md font-mono break-all">
            {reproCmd(trace.trace_id)}
          </code>
          <Button variant="outline" size="sm" onClick={handleCopyRepro}>
            {copied ? "Copied!" : "Copy"}
          </Button>
        </div>
      </section>

      {/* Artifacts */}
      {Object.keys(trace.artifacts).length > 0 && (
        <section className="space-y-1">
          <p className="text-xs text-muted-foreground font-medium">Artifacts</p>
          <ul className="text-xs space-y-0.5">
            {Object.entries(trace.artifacts).map(([k, v]) => (
              <li key={k} className="flex gap-2">
                <span className="font-mono text-muted-foreground">{k}</span>
                <span className="font-mono">{String(v)}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
