"use client";

import * as React from "react";
import { useParams, useSearchParams, useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { VirtualList } from "@/components/virtual/virtual-list";
import { useListKeyboardNav } from "@/hooks/use-keyboard-nav";
import { traceLink } from "@/lib/deeplink";
import { copyToClipboard } from "@/lib/clipboard";
import type { Step } from "@/lib/schema";
import { cn } from "@/lib/utils";

export const dynamic = "force-dynamic";

/** Collapsible section of step detail */
function Section({
  title, children, defaultOpen = false,
}: { title: string; children: React.ReactNode; defaultOpen?: boolean }) {
  const [open, setOpen] = React.useState(defaultOpen);
  return (
    <div className="border-b">
      <button
        onClick={() => setOpen((o) => !o)}
        className="w-full text-left px-3 py-1.5 text-xs font-medium text-muted-foreground hover:bg-accent flex justify-between"
      >
        {title}
        <span>{open ? "▲" : "▼"}</span>
      </button>
      {open && <div className="px-3 py-2 text-xs">{children}</div>}
    </div>
  );
}

function JsonBlock({ data }: { data: unknown }) {
  return (
    <pre className="text-xs bg-muted rounded p-2 overflow-x-auto max-h-60 whitespace-pre-wrap break-words">
      {JSON.stringify(data, null, 2)}
    </pre>
  );
}

function StepDetail({ step, index }: { step: Step; index: number }) {
  return (
    <div className="h-full overflow-y-auto text-sm">
      <div className="px-3 py-2 border-b flex items-center gap-2">
        <span className="font-mono text-xs text-muted-foreground">Step {index}</span>
        <Badge variant={step.done ? "default" : "secondary"} className="text-xs">
          {step.done ? `done: ${step.done_reason || "ok"}` : "active"}
        </Badge>
        <span className="ml-auto text-xs text-muted-foreground">
          rew={step.reward.toFixed(3)} lat={step.latency_s.toFixed(2)}s
        </span>
      </div>
      <Section title="Action" defaultOpen>
        <JsonBlock data={step.action} />
      </Section>
      <Section title="Observation">
        <JsonBlock data={step.obs} />
      </Section>
      {(step.stdout || step.stderr) && (
        <Section title="stdout / stderr">
          {step.stdout && <pre className="text-xs font-mono bg-muted rounded p-2 max-h-40 overflow-y-auto whitespace-pre-wrap">{step.stdout}</pre>}
          {step.stderr && <pre className="text-xs font-mono text-destructive bg-muted rounded p-2 max-h-40 overflow-y-auto whitespace-pre-wrap mt-1">{step.stderr}</pre>}
        </Section>
      )}
      {step.judge && (
        <Section title="Judge">
          <JsonBlock data={step.judge} />
        </Section>
      )}
      <Section title="Info">
        <JsonBlock data={step.info} />
      </Section>
      <Section title="Raw JSON">
        <JsonBlock data={step} />
      </Section>
    </div>
  );
}

function TraceContent() {
  const { id } = useParams<{ id: string }>();
  const searchParams = useSearchParams();
  const router = useRouter();

  const initialStep = parseInt(searchParams.get("step") ?? "0", 10);
  const [selectedStep, setSelectedStep] = React.useState(isNaN(initialStep) ? 0 : initialStep);
  const [copied, setCopied] = React.useState(false);

  const { data: trace, isLoading, error } = useQuery({
    queryKey: ["trace", id],
    queryFn: () => api.trace(id),
    enabled: !!id,
  });

  const steps = trace?.steps ?? [];

  // j/k for step list
  useListKeyboardNav({
    count: steps.length,
    selectedIndex: selectedStep,
    onSelectIndex: (i) => {
      setSelectedStep(i);
      // update URL without re-fetch
      const p = new URLSearchParams(searchParams.toString());
      p.set("step", String(i));
      router.replace(`/traces/${id}?${p}`, { scroll: false });
    },
  });

  async function handleCopyLink() {
    const ok = await copyToClipboard(window.location.origin + traceLink(id, selectedStep));
    if (ok) { setCopied(true); setTimeout(() => setCopied(false), 2000); }
  }

  if (isLoading) return <p className="text-sm text-muted-foreground">Loading…</p>;
  if (error || !trace) return <p className="text-sm text-destructive">Trace not found.</p>;

  const step = steps[selectedStep];

  return (
    <div className="flex flex-col h-[calc(100vh-72px)]">
      {/* Header bar */}
      <div className="flex items-center gap-3 pb-2 border-b shrink-0">
        <Button variant="ghost" size="sm" onClick={() => router.back()}>←</Button>
        <h1 className="text-sm font-mono truncate">{trace.trace_id}</h1>
        <span className="text-xs text-muted-foreground">{steps.length} steps</span>
        <Button variant="outline" size="sm" className="ml-auto" onClick={handleCopyLink}>
          {copied ? "Copied!" : "⎘ Copy link"}
        </Button>
      </div>

      {/* 3-pane layout */}
      <div className="flex flex-1 overflow-hidden">
        {/* Pane 1: Step list (virtualized) */}
        <div className="w-52 shrink-0 border-r flex flex-col overflow-hidden">
          <p className="text-xs font-medium text-muted-foreground px-2 py-1 border-b">
            Steps
          </p>
          <VirtualList
            items={steps}
            estimateSize={() => 28}
            selectedIndex={selectedStep}
            onSelectIndex={setSelectedStep}
            containerClassName="flex-1"
            renderItem={(s, idx, isSel) => (
              <div
                className={cn(
                  "flex items-center gap-1.5 px-2 text-xs border-b cursor-pointer hover:bg-accent transition-colors",
                  isSel ? "bg-accent" : ""
                )}
                style={{ height: 28 }}
              >
                <span className="w-6 text-right text-muted-foreground">{idx}</span>
                <span
                  className={cn(
                    "w-2 h-2 rounded-full shrink-0",
                    s.done ? "bg-green-500" : "bg-muted-foreground/40"
                  )}
                />
                <span className="truncate flex-1">{s.reward.toFixed(2)}</span>
              </div>
            )}
          />
        </div>

        {/* Pane 2: Step detail */}
        <div className="flex-1 overflow-hidden border-r">
          {step ? (
            <StepDetail step={step} index={selectedStep} />
          ) : (
            <p className="text-xs text-muted-foreground p-3">Select a step</p>
          )}
        </div>

        {/* Pane 3: Artifacts */}
        <div className="w-64 shrink-0 overflow-y-auto">
          <p className="text-xs font-medium text-muted-foreground px-3 py-1.5 border-b">
            Artifacts
          </p>
          {Object.keys(trace.artifacts).length === 0 ? (
            <p className="text-xs text-muted-foreground px-3 py-2">None</p>
          ) : (
            <ul className="text-xs divide-y">
              {Object.entries(trace.artifacts).map(([k, v]) => (
                <li key={k} className="px-3 py-1.5 space-y-0.5">
                  <p className="font-mono text-muted-foreground">{k}</p>
                  <p className="font-mono break-all">{String(v)}</p>
                </li>
              ))}
            </ul>
          )}
          {/* Meta */}
          <p className="text-xs font-medium text-muted-foreground px-3 py-1.5 border-t mt-2">
            Cost
          </p>
          <ul className="text-xs divide-y">
            {Object.entries(trace.cost).map(([k, v]) => (
              <li key={k} className="px-3 py-1.5 flex justify-between">
                <span className="text-muted-foreground">{k}</span>
                <span className="font-mono">{String(v)}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}

export default function TracePage() {
  return (
    <React.Suspense fallback={<p className="text-sm text-muted-foreground">Loading…</p>}>
      <TraceContent />
    </React.Suspense>
  );
}
