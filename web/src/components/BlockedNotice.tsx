"use client";

export function BlockedNotice({
  code,
  message,
  onSuggestAlternative,
}: {
  code: string;
  message: string;
  onSuggestAlternative?: (prompt: string) => void;
}) {
  return (
    <div
      role="alert"
      className="rounded-[12px] border border-[#ffc9c9] bg-[#fff5f5] p-3 text-sm text-[var(--text)]"
    >
      <div className="flex items-start gap-2.5">
        <span
          aria-hidden="true"
          className="mt-0.5 inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-[var(--danger)] text-xs font-bold text-white"
        >
          !
        </span>
        <div className="min-w-0 flex-1">
          <div className="font-mono-code text-xs font-semibold text-[var(--danger)]">
            Blocked · {code}
          </div>
          <p className="mt-0.5 text-xs text-[var(--text)]">{message}</p>
          {onSuggestAlternative && (
            <button
              type="button"
              onClick={() =>
                onSuggestAlternative("Suggest a safe alternative within my diet, allergies, and budget")
              }
              className="mt-2 inline-flex items-center rounded-full border border-[#ffa8a8] bg-white px-3 py-1 text-xs font-medium text-[var(--danger)] transition hover:bg-[#fff0f0] focus-visible:outline-2 focus-visible:outline-[var(--danger)]"
            >
              Show safe alternative →
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
