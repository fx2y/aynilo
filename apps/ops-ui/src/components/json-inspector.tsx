"use client";

import * as React from "react";
import { cn } from "@/lib/utils";

type JsonValue = string | number | boolean | null | JsonValue[] | { [key: string]: JsonValue };

type Mode = "summary" | "expanded" | "raw";

interface JsonInspectorProps {
  /** Data to render. */
  data: unknown;
  /** Initial render mode. */
  defaultMode?: Mode;
  /** Max depth before collapsing sub-trees in expanded mode. */
  maxDepth?: number;
  className?: string;
  label?: string;
}

function Summary({ data }: { data: unknown }) {
  if (data === null) return <span className="text-muted-foreground italic">null</span>;
  if (Array.isArray(data)) return <span className="text-muted-foreground">[…{data.length} items]</span>;
  if (typeof data === "object") {
    const keys = Object.keys(data as object);
    return <span className="text-muted-foreground">{`{${keys.slice(0, 3).join(", ")}${keys.length > 3 ? ", …" : ""}}`}</span>;
  }
  return <span className="font-mono text-xs truncate max-w-xs">{String(data)}</span>;
}

function JsonNode({ value, depth, maxDepth }: { value: JsonValue; depth: number; maxDepth: number }) {
  const [open, setOpen] = React.useState(depth < 2);

  if (value === null) return <span className="text-muted-foreground">null</span>;
  if (typeof value === "boolean") return <span className="text-blue-500">{String(value)}</span>;
  if (typeof value === "number") return <span className="text-emerald-600">{String(value)}</span>;
  if (typeof value === "string") return <span className="text-amber-600 break-all">&quot;{value}&quot;</span>;

  if (Array.isArray(value)) {
    if (!open || depth >= maxDepth) {
      return (
        <button onClick={() => setOpen(true)} className="text-muted-foreground text-xs hover:underline">
          [{value.length}]
        </button>
      );
    }
    return (
      <span>
        <button onClick={() => setOpen(false)} className="text-muted-foreground text-xs hover:underline">[{value.length}] ▲</button>
        <div className="pl-4 border-l border-border ml-1">
          {value.map((v, i) => (
            <div key={i} className="py-0.5">
              <span className="text-muted-foreground text-xs">{i}: </span>
              <JsonNode value={v as JsonValue} depth={depth + 1} maxDepth={maxDepth} />
            </div>
          ))}
        </div>
      </span>
    );
  }

  // Object
  const entries = Object.entries(value as { [k: string]: JsonValue });
  if (!open || depth >= maxDepth) {
    return (
      <button onClick={() => setOpen(true)} className="text-muted-foreground text-xs hover:underline">
        {`{${entries.length}}`}
      </button>
    );
  }
  return (
    <span>
      <button onClick={() => setOpen(false)} className="text-muted-foreground text-xs hover:underline">{`{${entries.length}} ▲`}</button>
      <div className="pl-4 border-l border-border ml-1">
        {entries.map(([k, v]) => (
          <div key={k} className="py-0.5">
            <span className="text-blue-700 text-xs font-medium">{k}: </span>
            <JsonNode value={v} depth={depth + 1} maxDepth={maxDepth} />
          </div>
        ))}
      </div>
    </span>
  );
}

/**
 * Progressive JSON inspector: summary → expanded → raw.
 * Memoizes expensive pretty-print; never dumps full JSON by default.
 */
export function JsonInspector({ data, defaultMode = "summary", maxDepth = 4, className, label }: JsonInspectorProps) {
  const [mode, setMode] = React.useState<Mode>(defaultMode);

  const rawStr = React.useMemo(
    () => JSON.stringify(data, null, 2),
    [data]
  );

  return (
    <div className={cn("text-xs rounded-md border bg-muted/30 overflow-hidden", className)}>
      <div className="flex items-center gap-1 px-2 py-1 bg-muted border-b">
        {label && <span className="text-xs font-medium text-muted-foreground mr-2">{label}</span>}
        {(["summary", "expanded", "raw"] as Mode[]).map((m) => (
          <button
            key={m}
            onClick={() => setMode(m)}
            className={cn(
              "px-2 py-0.5 rounded text-xs capitalize transition-colors",
              mode === m ? "bg-background text-foreground shadow-sm" : "text-muted-foreground hover:text-foreground"
            )}
          >
            {m}
          </button>
        ))}
      </div>
      <div className="p-2 overflow-auto max-h-72">
        {mode === "summary" && <Summary data={data} />}
        {mode === "expanded" && (
          <JsonNode value={data as JsonValue} depth={0} maxDepth={maxDepth} />
        )}
        {mode === "raw" && (
          <pre className="font-mono whitespace-pre-wrap break-words text-xs">{rawStr}</pre>
        )}
      </div>
    </div>
  );
}
