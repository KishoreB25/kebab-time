"use client";

import type { OrderView } from "@/lib/types";

const STEPS = [
  { key: "PLACED", label: "Placed" },
  { key: "ACCEPTED", label: "Accepted" },
  { key: "PREPARING", label: "Prep" },
  { key: "OUT_FOR_DELIVERY", label: "On way" },
  { key: "DELIVERED", label: "Done" },
];

export function OrderTracker3D({ order }: { order: OrderView }) {
  const cancelled = order.status === "CANCELLED";
  const activeIdx = cancelled ? -1 : STEPS.findIndex((s) => s.key === order.status);
  const progressPct = cancelled
    ? 0
    : activeIdx <= 0
      ? 8
      : Math.round((activeIdx / (STEPS.length - 1)) * 100);

  return (
    <div className="rounded-[12px] border border-[var(--border)] bg-[var(--bg)] p-3">
      <div className="flex items-center justify-between gap-2 text-xs">
        <span className="truncate font-semibold text-[var(--text)]">
          {order.restaurant_name}
        </span>
        <span
          className={`shrink-0 rounded-full px-2 py-0.5 text-[10px] font-semibold ${
            cancelled
              ? "bg-[#fff5f5] text-[var(--danger)]"
              : order.status === "DELIVERED"
                ? "bg-[#ebfbee] text-[var(--success)]"
                : "bg-[#fff4e6] text-[var(--primary)]"
          }`}
        >
          {cancelled ? "✕ CANCELLED" : `● ${order.status.replaceAll("_", " ")}`}
        </span>
      </div>

      <div className="mt-1 flex items-center justify-between text-[11px] text-[var(--muted)]">
        <span className="font-mono-code">₹{order.total}</span>
        <span>ETA ~{order.eta_minutes} min</span>
      </div>

      {!cancelled && (
        <div className="iso-stage mt-3">
          <div className="iso-track rounded-lg border border-[var(--border)] bg-[var(--surface)] px-2.5 pb-2 pt-3 shadow-inner">
            <div className="relative h-2 w-full rounded-full bg-[var(--surface-warm)]">
              <div
                className="h-2 rounded-full bg-gradient-to-r from-[var(--primary)] to-[var(--accent)] transition-all duration-700"
                style={{ width: `${progressPct}%` }}
              />
              <span
                aria-hidden="true"
                className="absolute top-1/2 -translate-x-1/2 -translate-y-1/2 text-xs transition-all duration-700"
                style={{ left: `${progressPct}%` }}
              >
                🛵
              </span>
            </div>

            <div className="mt-2.5 grid grid-cols-5 gap-1 text-center text-[9px] font-medium">
              {STEPS.map((step, i) => (
                <span
                  key={step.key}
                  className={
                    i <= activeIdx
                      ? "font-semibold text-[var(--primary)]"
                      : "text-[var(--muted)]"
                  }
                >
                  {step.label}
                </span>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
