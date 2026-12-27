"use client";

import { useState } from "react";
import type { CartView, OrderView } from "@/lib/types";
import { OrderTracker3D } from "./OrderTracker3D";

function CartBody({
  cart,
  latestOrder,
}: {
  cart: CartView | null;
  latestOrder: OrderView | null;
}) {
  const hasItems = Boolean(cart && cart.items.length > 0);

  return (
    <div className="space-y-4">
      <div>
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold text-[var(--text)]">Live Cart</h2>
          <span className="font-mono-code text-[11px] text-[var(--muted)]">
            {hasItems ? `v${cart!.version} · ${cart!.item_count} item(s)` : "empty"}
          </span>
        </div>
        <p className="mt-0.5 text-[11px] text-[var(--muted)]">
          Synced live from MCP. Edit items in chat.
        </p>
      </div>

      {hasItems && cart ? (
        <div className="space-y-3 rounded-[12px] border border-[var(--border)] bg-[var(--bg)] p-3">
          <div className="flex items-center justify-between gap-2">
            <span className="truncate text-xs font-semibold text-[var(--text)]">
              {cart.restaurant_name ?? cart.restaurant_id}
            </span>
            {cart.eta_minutes !== null && (
              <span className="shrink-0 text-[11px] text-[var(--muted)]">
                ~{cart.eta_minutes} min
              </span>
            )}
          </div>

          <ul className="space-y-1.5 border-t border-[var(--border)] pt-2 text-xs">
            {cart.items.map((item) => (
              <li key={item.dish_id} className="flex items-start justify-between gap-2">
                <span className="min-w-0 text-[var(--text)]">
                  <span className="font-mono-code font-semibold">{item.quantity}×</span>{" "}
                  {item.name}
                </span>
                <span className="font-mono-code shrink-0 text-[var(--muted)]">
                  ₹{item.line_total}
                </span>
              </li>
            ))}
          </ul>

          <div className="flex items-center justify-between border-t border-[var(--border)] pt-2 text-xs">
            <span className="font-semibold text-[var(--text)]">Total</span>
            <span className="font-mono-code text-sm font-bold text-[var(--primary)]">
              ₹{cart.total}
            </span>
          </div>

          {(cart.max_total !== null || cart.exclude_allergens.length > 0) && (
            <div className="flex flex-wrap gap-1.5 pt-1">
              {cart.max_total !== null && (
                <span className="rounded-full border border-[var(--border)] bg-[var(--surface)] px-2 py-0.5 text-[10px] font-medium text-[var(--text)]">
                  Cap: ≤ ₹{cart.max_total}
                </span>
              )}
              {cart.exclude_allergens.map((a) => (
                <span
                  key={a}
                  className="rounded-full border border-[#ffc9c9] bg-[#fff5f5] px-2 py-0.5 text-[10px] font-medium text-[var(--danger)]"
                >
                  No {a}
                </span>
              ))}
            </div>
          )}
        </div>
      ) : (
        <div className="rounded-[12px] border border-dashed border-[var(--border)] bg-[var(--bg)] p-4 text-center text-xs text-[var(--muted)]">
          Your cart is empty. Ask Genie for something tasty!
        </div>
      )}

      {latestOrder && (
        <div className="space-y-2 border-t border-[var(--border)] pt-4">
          <h3 className="text-xs font-bold uppercase tracking-wide text-[var(--muted)]">
            Latest Order
          </h3>
          <OrderTracker3D order={latestOrder} />
        </div>
      )}
    </div>
  );
}

export function CartPanel({
  cart,
  latestOrder,
}: {
  cart: CartView | null;
  latestOrder: OrderView | null;
}) {
  const [sheetOpen, setSheetOpen] = useState(false);
  const count = cart?.item_count ?? 0;
  const total = cart?.total ?? 0;

  return (
    <>
      {/* Desktop right rail */}
      <aside className="hidden w-80 shrink-0 border-l border-[var(--border)] bg-[var(--surface)] p-4 md:block">
        <CartBody cart={cart} latestOrder={latestOrder} />
      </aside>

      {/* Mobile sticky bar */}
      <div className="fixed inset-x-0 bottom-0 z-30 border-t border-[var(--border)] bg-[var(--surface)]/95 px-4 py-2.5 backdrop-blur md:hidden">
        <button
          type="button"
          onClick={() => setSheetOpen(true)}
          className="flex w-full items-center justify-between rounded-[12px] bg-[var(--primary)] px-4 py-2.5 text-xs font-semibold text-white shadow-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--primary)]"
        >
          <span>Cart ({count})</span>
          <span className="font-mono-code">₹{total} · View ↑</span>
        </button>
      </div>

      {/* Mobile bottom sheet */}
      {sheetOpen && (
        <div
          className="fixed inset-0 z-40 flex items-end bg-black/40 md:hidden"
          onClick={() => setSheetOpen(false)}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Live cart"
            className="max-h-[82vh] w-full overflow-y-auto rounded-t-[20px] border-t border-[var(--border)] bg-[var(--surface)] p-5 shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mb-3 flex items-center justify-between">
              <div className="mx-auto h-1.5 w-10 rounded-full bg-[var(--border)]" />
              <button
                type="button"
                onClick={() => setSheetOpen(false)}
                className="rounded-lg px-2 py-1 text-xs font-medium text-[var(--muted)] hover:bg-[var(--surface-warm)]"
              >
                Close ✕
              </button>
            </div>
            <CartBody cart={cart} latestOrder={latestOrder} />
          </div>
        </div>
      )}
    </>
  );
}
