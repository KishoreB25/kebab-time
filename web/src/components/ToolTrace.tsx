"use client";

import { useState } from "react";
import type { ToolTraceEntry } from "@/lib/types";

export function ToolTrace({ entry }: { entry: ToolTraceEntry }) {
  const [open, setOpen] = useState(false);

  const statusLabel = entry.pending
    ? "running"
    : entry.ok
      ? "ok"
      : entry.error_code
        ? `blocked: ${entry.error_code}`
        : "blocked";

  const statusClass = entry.pending
    ? "border-[var(--border)] bg-[var(--surface-warm)] text-[var(--muted)]"
    : entry.ok
      ? "border-[#b2f2bb] bg-[#ebfbee] text-[var(--success)]"
      : "border-[#ffc9c9] bg-[#fff5f5] text-[var(--danger)]";

  return (
    <div className="rounded-[10px] border border-[var(--border)] bg-[var(--surface)] text-xs">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        className="flex w-full items-center justify-between gap-2 rounded-[10px] px-3 py-2 text-left transition-colors hover:bg-[var(--surface-warm)] focus-visible:outline-2 focus-visible:outline-[var(--primary)]"
      >
        <span className="flex min-w-0 items-center gap-2">
          <span aria-hidden="true" className="text-[var(--muted)]">
            {open ? "▾" : "▸"}
          </span>
          <span className="font-mono-code truncate font-semibold text-[var(--text)]">
            tool: {entry.name}
          </span>
          <span
            className={`inline-flex shrink-0 items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium ${statusClass}`}
          >
            <span aria-hidden="true">
              {entry.pending ? "…" : entry.ok ? "✓" : "✕"}
            </span>
            {statusLabel}
          </span>
        </span>
        {typeof entry.duration_ms === "number" && (
          <span className="font-mono-code shrink-0 text-[11px] text-[var(--muted)]">
            {entry.duration_ms}ms
          </span>
        )}
      </button>

      {open && (
        <div className="grid gap-2 border-t border-[var(--border)] bg-[var(--bg)] p-3">
          {entry.arguments && (
            <div>
              <div className="mb-1 text-[10px] font-semibold uppercase tracking-wide text-[var(--muted)]">
                Input
              </div>
              <pre className="font-mono-code max-h-40 overflow-auto rounded-lg border border-[var(--border)] bg-[var(--surface)] p-2 text-[11px] text-[var(--text)]">
                {JSON.stringify(entry.arguments, null, 2)}
              </pre>
            </div>
          )}
          {entry.result && (
            <div>
              <div className="mb-1 text-[10px] font-semibold uppercase tracking-wide text-[var(--muted)]">
                Output
              </div>
              <pre className="font-mono-code max-h-56 overflow-auto rounded-lg border border-[var(--border)] bg-[var(--surface)] p-2 text-[11px] text-[var(--text)]">
                {JSON.stringify(entry.result, null, 2)}
              </pre>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
