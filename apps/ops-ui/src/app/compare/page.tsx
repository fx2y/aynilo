"use client";

import * as React from "react";
import { useSearchParams, useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { api } from "@/lib/api/client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import { compareLink, runLink } from "@/lib/deeplink";
import { copyToClipboard } from "@/lib/clipboard";

export const dynamic = "force-dynamic";

function DeltaBadge({ delta }: { delta?: number }) {
  if (delta === undefined) return <span className="text-muted-foreground">—</span>;
  const sign = delta > 0 ? "+" : "";
  const cls = delta > 0 ? "text-green-600" : delta < 0 ? "text-destructive" : "text-muted-foreground";
  return <span className={cls}>{sign}{delta.toFixed(3)}</span>;
}

function CompareContent() {
  const searchParams = useSearchParams();
  const router = useRouter();

  const [baseInput, setBaseInput] = React.useState(searchParams.get("base") ?? "");
  const [candInput, setCandInput] = React.useState(searchParams.get("cand") ?? "");
  const [copied, setCopied] = React.useState(false);

  const base = searchParams.get("base") ?? "";
  const cand = searchParams.get("cand") ?? "";

  const { data, isLoading, error } = useQuery({
    queryKey: ["compare", base, cand],
    queryFn: () => api.compare({ base, cand, changed_only: false }),
    enabled: !!base && !!cand,
  });

  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!baseInput || !candInput) return;
    router.push(compareLink(baseInput.trim(), candInput.trim()));
  }

  async function handleCopy() {
    const ok = await copyToClipboard(window.location.href);
    if (ok) { setCopied(true); setTimeout(() => setCopied(false), 2000); }
  }

  // Sort: changed (failing) first, then by task_id
  const tasks = React.useMemo(() => {
    if (!data?.tasks) return [];
    return [...data.tasks].sort((a, b) => {
      if (a.changed !== b.changed) return b.changed ? 1 : -1;
      return a.task_id.localeCompare(b.task_id);
    });
  }, [data?.tasks]);

  return (
    <div className="space-y-6 max-w-5xl">
      <div className="flex items-center gap-2">
        <h1 className="text-xl font-semibold">Compare</h1>
        {base && cand && (
          <Button variant="ghost" size="sm" className="ml-auto" onClick={handleCopy}>
            {copied ? "Copied!" : "⎘ Share link"}
          </Button>
        )}
      </div>

      {/* Input form */}
      <form onSubmit={submit} className="flex gap-2 items-end flex-wrap">
        <div className="space-y-1 flex-1 min-w-40">
          <label className="text-xs text-muted-foreground font-medium">Base run ID</label>
          <input
            value={baseInput}
            onChange={(e) => setBaseInput(e.target.value)}
            className="w-full border rounded-md px-3 py-1.5 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-ring"
            placeholder="run_id_base…"
          />
        </div>
        <div className="space-y-1 flex-1 min-w-40">
          <label className="text-xs text-muted-foreground font-medium">Candidate run ID</label>
          <input
            value={candInput}
            onChange={(e) => setCandInput(e.target.value)}
            className="w-full border rounded-md px-3 py-1.5 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-ring"
            placeholder="run_id_cand…"
          />
        </div>
        <Button type="submit">Compare</Button>
      </form>

      {isLoading && <p className="text-sm text-muted-foreground">Loading…</p>}
      {error && <p className="text-sm text-destructive">Failed to compare runs.</p>}

      {data && (
        <>
          {/* Summary header */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
            {[
              ["Δ Score", <DeltaBadge key="s" delta={data.delta_score} />],
              ["Δ Cost", <DeltaBadge key="c" delta={data.delta_cost_usd} />],
              ["Base", <Link key="b" href={runLink(data.base_run_id)} className="font-mono underline text-xs">{data.base_run_id}</Link>],
              ["Cand", <Link key="k" href={runLink(data.cand_run_id)} className="font-mono underline text-xs">{data.cand_run_id}</Link>],
            ].map(([label, val]) => (
              <div key={String(label)} className="rounded-md border p-3">
                <p className="text-xs text-muted-foreground">{label}</p>
                <p className="font-medium mt-0.5">{val}</p>
              </div>
            ))}
          </div>

          {/* Tasks delta table – changed first */}
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Task ID</TableHead>
                <TableHead>Base status</TableHead>
                <TableHead>Cand status</TableHead>
                <TableHead className="text-right">Base score</TableHead>
                <TableHead className="text-right">Cand score</TableHead>
                <TableHead className="text-right">Δ Score</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {tasks.length === 0 && (
                <TableRow>
                  <TableCell colSpan={6} className="text-center text-muted-foreground">
                    No tasks found.
                  </TableCell>
                </TableRow>
              )}
              {tasks.map((t) => (
                <TableRow key={t.task_id} className={t.changed ? "bg-destructive/5" : ""}>
                  <TableCell className="font-mono text-xs">{t.task_id}</TableCell>
                  <TableCell>
                    <Badge variant="secondary">{t.base_status}</Badge>
                  </TableCell>
                  <TableCell>
                    <Badge variant="secondary">{t.cand_status}</Badge>
                  </TableCell>
                  <TableCell className="text-right text-xs">
                    {t.base_score?.toFixed(3) ?? "—"}
                  </TableCell>
                  <TableCell className="text-right text-xs">
                    {t.cand_score?.toFixed(3) ?? "—"}
                  </TableCell>
                  <TableCell className="text-right">
                    <DeltaBadge delta={t.delta_score} />
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </>
      )}
    </div>
  );
}

export default function ComparePage() {
  return (
    <React.Suspense fallback={<p className="text-sm text-muted-foreground">Loading…</p>}>
      <CompareContent />
    </React.Suspense>
  );
}
