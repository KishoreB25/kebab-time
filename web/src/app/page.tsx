export default function HomePage() {
  const apiUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

  return (
    <main className="mx-auto flex min-h-screen max-w-3xl flex-col items-center justify-center px-6 py-16">
      <div className="w-full rounded-[18px] border border-[var(--border)] bg-[var(--surface)] p-8 shadow-sm">
        <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-[var(--border)] bg-[var(--bg)] px-3 py-1 text-xs font-medium text-[var(--primary)]">
          <span aria-hidden="true" className="h-2 w-2 rounded-full bg-[var(--success)]" />
          Phase 1 Scaffold
        </div>

        <h1 className="text-3xl font-bold tracking-tight text-[var(--text)]">
          Twiggy Genie — scaffold live
        </h1>

        <p className="mt-3 text-sm leading-relaxed text-[var(--muted)]">
          Safe food ordering over remote Streamable HTTP MCP. Guardrails live in backend services
          and Postgres transactions—never only in prompts.
        </p>

        <div className="mt-6 grid gap-3 sm:grid-cols-3">
          <div className="rounded-[12px] border border-[var(--border)] bg-[var(--bg)] p-3">
            <div className="text-xs text-[var(--muted)]">MCP Surface</div>
            <div className="font-mono-code mt-1 text-xs font-semibold">/mcp (8 tools)</div>
          </div>
          <div className="rounded-[12px] border border-[var(--border)] bg-[var(--bg)] p-3">
            <div className="text-xs text-[var(--muted)]">API Base</div>
            <div className="font-mono-code mt-1 truncate text-xs font-semibold">{apiUrl}</div>
          </div>
          <div className="rounded-[12px] border border-[var(--border)] bg-[var(--bg)] p-3">
            <div className="text-xs text-[var(--muted)]">Dataset</div>
            <div className="font-mono-code mt-1 text-xs font-semibold">120 rest · 3,000 dishes</div>
          </div>
        </div>
      </div>
    </main>
  );
}
