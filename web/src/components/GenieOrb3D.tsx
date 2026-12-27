"use client";

import { useState } from "react";

export type OrbState = "idle" | "thinking" | "blocked" | "confirmed";

const STATE_PALETTE: Record<
  OrbState,
  { core: string; glow: string; ring: string; label: string }
> = {
  idle: {
    core: "radial-gradient(circle at 32% 28%, #ffe8cc 0%, #f59f00 38%, #e8590c 78%, #9c2c00 100%)",
    glow: "rgba(232, 89, 12, 0.28)",
    ring: "rgba(232, 89, 12, 0.42)",
    label: "Ready",
  },
  thinking: {
    core: "radial-gradient(circle at 30% 25%, #fff4e6 0%, #ffa94d 35%, #e8590c 75%, #7a2100 100%)",
    glow: "rgba(245, 159, 0, 0.42)",
    ring: "rgba(245, 159, 0, 0.7)",
    label: "Thinking",
  },
  blocked: {
    core: "radial-gradient(circle at 32% 28%, #ffe3e3 0%, #fa5252 40%, #c92a2a 80%, #6b1111 100%)",
    glow: "rgba(201, 42, 42, 0.34)",
    ring: "rgba(201, 42, 42, 0.55)",
    label: "Rule blocked",
  },
  confirmed: {
    core: "radial-gradient(circle at 32% 28%, #d3f9d8 0%, #51cf66 40%, #2b8a3e 80%, #144d21 100%)",
    glow: "rgba(43, 138, 62, 0.34)",
    ring: "rgba(43, 138, 62, 0.55)",
    label: "Confirmed",
  },
};

export function GenieOrb3D({
  state = "idle",
  size = "hero",
}: {
  state?: OrbState;
  size?: "hero" | "mini" | "welcome";
}) {
  const [tilt, setTilt] = useState({ x: 0, y: 0 });
  const palette = STATE_PALETTE[state];

  if (size === "mini") {
    return (
      <span
        className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full shadow-sm"
        style={{
          background: palette.core,
          boxShadow: `0 4px 12px ${palette.glow}, inset -3px -4px 8px rgba(0,0,0,0.22)`,
        }}
        title={`Genie status: ${palette.label}`}
        aria-label={`Genie status: ${palette.label}`}
      >
        <span
          aria-hidden="true"
          className="h-2.5 w-2.5 -translate-x-1 -translate-y-1 rounded-full bg-white/70 blur-[1px]"
        />
      </span>
    );
  }

  const dim = size === "hero" ? "h-56 w-56 sm:h-64 sm:w-64" : "h-28 w-28";
  const ringDim = size === "hero" ? "h-64 w-64 sm:h-72 sm:w-72" : "h-36 w-36";

  return (
    <div
      className="relative flex select-none items-center justify-center"
      style={{ perspective: "900px" }}
      onMouseMove={(e) => {
        if (size !== "hero") return;
        const r = e.currentTarget.getBoundingClientRect();
        setTilt({
          x: ((e.clientY - r.top) / r.height - 0.5) * -14,
          y: ((e.clientX - r.left) / r.width - 0.5) * 14,
        });
      }}
      onMouseLeave={() => setTilt({ x: 0, y: 0 })}
    >
      {/* Ambient aura */}
      <div
        aria-hidden="true"
        className="genie-pulse absolute rounded-full blur-3xl"
        style={{
          width: size === "hero" ? "18rem" : "8.5rem",
          height: size === "hero" ? "18rem" : "8.5rem",
          background: palette.glow,
        }}
      />

      {/* Tilted 3D group */}
      <div
        className="relative flex items-center justify-center transition-transform duration-200 ease-out"
        style={{
          transformStyle: "preserve-3d",
          transform: `rotateX(${tilt.x}deg) rotateY(${tilt.y}deg)`,
        }}
      >
        {/* Orbit ring 1 */}
        <div
          aria-hidden="true"
          className={`genie-orbit absolute ${ringDim} rounded-full border-2 border-dashed`}
          style={{ borderColor: palette.ring }}
        />

        {/* Orbit ring 2 */}
        <div
          aria-hidden="true"
          className={`genie-orbit-reverse absolute ${dim} rounded-full border`}
          style={{ borderColor: palette.ring, transform: "scale(1.22)" }}
        />

        {/* Main 3D sphere / cloche */}
        <div
          className={`genie-float relative flex ${dim} items-center justify-center rounded-full`}
          style={{
            background: palette.core,
            boxShadow: `0 24px 48px ${palette.glow}, inset -12px -16px 32px rgba(0,0,0,0.28), inset 10px 10px 26px rgba(255,255,255,0.45)`,
          }}
        >
          {/* Specular highlight */}
          <div
            aria-hidden="true"
            className="absolute left-[18%] top-[14%] h-[24%] w-[36%] rounded-full bg-white/45 blur-[6px]"
          />
          {/* Stylized cloche glyph */}
          <svg
            aria-hidden="true"
            viewBox="0 0 64 64"
            className={size === "hero" ? "h-24 w-24 text-white drop-shadow-md" : "h-12 w-12 text-white drop-shadow"}
            fill="none"
            stroke="currentColor"
            strokeWidth="2.6"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <circle cx="32" cy="18" r="3" fill="currentColor" />
            <path d="M12 42a20 20 0 0 1 40 0" />
            <path d="M8 42h48" />
            <path d="M14 48h36" />
          </svg>
        </div>

        {/* Floating safety badges (hero only, lifted forward in Z space) */}
        {size === "hero" && (
          <>
            <div
              className="absolute -left-14 top-6 z-20 rounded-full border border-[var(--border)] bg-[var(--surface)]/95 px-3 py-1.5 text-xs font-semibold text-[var(--text)] shadow-md backdrop-blur"
              style={{ transform: "translateZ(48px)" }}
            >
              🛡️ Allergen-safe
            </div>
            <div
              className="absolute -right-16 top-1/2 z-20 -translate-y-1/2 rounded-full border border-[var(--border)] bg-[var(--surface)]/95 px-3 py-1.5 text-xs font-semibold text-[var(--text)] shadow-md backdrop-blur"
              style={{ transform: "translateY(-50%) translateZ(56px)" }}
            >
              ⚡ MCP Streamable
            </div>
            <div
              className="absolute -bottom-8 left-1/2 z-20 -translate-x-1/2 whitespace-nowrap rounded-full border border-[var(--border)] bg-[var(--surface)]/95 px-3 py-1.5 text-xs font-semibold text-[var(--text)] shadow-md backdrop-blur"
              style={{ transform: "translateX(-50%) translateZ(44px)" }}
            >
              ✓ 2-step &gt; ₹2,000
            </div>
          </>
        )}
      </div>
    </div>
  );
}
