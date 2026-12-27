"use client";

import { useEffect, useState } from "react";
import { useTilt3D } from "@/hooks/useTilt3D";
import type { ConfirmationData } from "@/lib/types";

function formatRemaining(ms: number): string {
  if (ms <= 0) return "Expired";
  const totalSec = Math.floor(ms / 1000);
  const m = Math.floor(totalSec / 60);
  const s = totalSec % 60;
  return `${m}:${String(s).padStart(2, "0")}`;
}

export function ConfirmationCard({
  data,
  confirming,
  onConfirm,
  onChange,
  onPreviewAgain,
}: {
  data: ConfirmationData;
  confirming: boolean;
  onConfirm: (confirmationId: string) => void;
  onChange: () => void;
  onPreviewAgain: () => void;
}) {
  const tilt = useTilt3D(3);
  const [remainingMs, setRemainingMs] = useState<number>(() =>
    Math.max(0, new Date(data.expires_at).getTime() - Date.now())
  );

  useEffect(() => {
    const tick = () => {
      setRemainingMs(Math.max(0, new Date(data.expires_at).getTime() - Date.now()));
    };
    tick();
    const id = window.setInterval(tick, 1000);
    return () => window.clearInterval(id);
  }, [data.expires_at]);

  const expired = remainingMs <= 0;
  const isLevel2 = data.level === 2;
  const isLarge = isLevel2 || data.warnings.includes("LARGE_ORDER") || data.total > 2000;

  return (
    <div
      style={tilt.style}
      onMouseMove={tilt.onMouseMove}
      onMouseLeave={tilt.onMouseLeave}
      className={`tilt-3d rounded-[14px] border p-4 shadow-sm ${
        isLevel2
          ? "border-[#ffa8a8] bg-[#fff5f5]"
          : isLarge
            ? "border-[#ffd8a8] bg-[#fff9db]"
            : "border-[var(--border)] bg-[var(--surface)]"
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span
            className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
              isLevel2
                ? "bg-[var(--danger)] text-white"
                : "bg-[var(--surface-warm)] text-[var(--primary)]"
            }`}
          >
            <span aria-hidden="true">{isLevel2 ? "⚠" : "🧾"}</span>
            {isLevel2 ? "Step 2 of 2 · Confirm again" : "Order preview"}
          </span>
          {data.restaurant_name && (
            <span className="text-xs font-semibold text-[var(--text)]">{data.restaurant_name}</span>
          )}
        </div>
        <span
          className={`font-mono-code text-[11px] font-semibold ${
            expired ? "text-[var(--danger)]" : "text-[var(--muted)]"
          }`}
        >
          {expired ? "⏱ Expired" : `⏱ ${formatRemaining(remainingMs)}`}
        </span>
      </div>

      {isLevel2 && (
        <p className="mt-2 text-xs font-semibold text-[var(--danger)]">
          This is a large order (above ₹2,000). Please confirm again to place it.
        </p>
      )}

      {data.items && data.items.length > 0 && (
        <ul className="mt-3 space-y-1 border-t border-[var(--border)] pt-2.5 text-xs">
          {data.items.map((item) => (
            <li key={item.dish_id} className="flex items-center justify-between gap-2">
              <span className="truncate text-[var(--text)]">
                {item.quantity} × {item.name}
              </span>
              <span className="font-mono-code shrink-0 text-[var(--muted)]">
                ₹{item.line_total}
              </span>
            </li>
          ))}
        </ul>
      )}

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border)] pt-2.5 text-xs">
        <div>
          <span className="text-[var(--muted)]">Total: </span>
          <span className="font-mono-code text-sm font-bold text-[var(--text)]">₹{data.total}</span>
          <span className="ml-2 text-[var(--muted)]">· ETA ~{data.eta_minutes} min</span>
        </div>
        {data.address && (
          <div className="truncate text-[var(--muted)]">📍 {data.address}</div>
        )}
      </div>

      {data.warnings.length > 0 && !isLevel2 && (
        <div className="mt-2 flex flex-wrap gap-1.5">
          {data.warnings.map((w) => (
            <span
              key={w}
              className="rounded-full border border-[#ffd43b] bg-[#fff9db] px-2 py-0.5 text-[11px] font-medium text-[#8a4b00]"
            >
              ⚠ {w === "OVER_PROFILE_BUDGET" ? "Over default budget" : w === "LARGE_ORDER" ? "Large order (> ₹2,000)" : w}
            </span>
          ))}
        </div>
      )}

      <div className="mt-3 flex flex-wrap gap-2">
        {expired ? (
          <button
            type="button"
            onClick={onPreviewAgain}
            className="rounded-[10px] border border-[var(--border)] bg-[var(--surface)] px-4 py-2 text-xs font-semibold text-[var(--text)] hover:bg-[var(--surface-warm)] focus-visible:outline-2 focus-visible:outline-[var(--primary)]"
          >
            Preview again
          </button>
        ) : (
          <button
            type="button"
            disabled={confirming}
            onClick={() => onConfirm(data.confirmation_id)}
            className={`rounded-[10px] px-4 py-2 text-xs font-semibold text-white transition disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-offset-2 ${
              isLevel2
                ? "bg-[var(--danger)] hover:opacity-90 focus-visible:outline-[var(--danger)]"
                : "bg-[var(--primary)] hover:bg-[var(--primary-hover)] focus-visible:outline-[var(--primary)]"
            }`}
          >
            {confirming
              ? "Confirming..."
              : isLevel2
                ? "Confirm large order"
                : "Confirm order"}
          </button>
        )}

        <button
          type="button"
          disabled={confirming}
          onClick={onChange}
          className="rounded-[10px] border border-[var(--border)] bg-[var(--surface)] px-3.5 py-2 text-xs font-medium text-[var(--muted)] hover:bg-[var(--surface-warm)] hover:text-[var(--text)] disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-[var(--primary)]"
        >
          Change
        </button>
      </div>

      <div className="font-mono-code mt-2 truncate text-[10px] text-[var(--muted)]">
        ID: {data.confirmation_id.slice(0, 12)}… · single-use
      </div>
    </div>
  );
}
