"use client";

import { useState } from "react";

/**
 * Pure CSS 3D layered food bowl & MCP safety diorama (zero WebGL bundle bloat).
 * Inspired by overhead bowl heroes (Just Eat) + floating checked dish chips (Foodhub).
 */
export function FoodHero3D() {
  const [tilt, setTilt] = useState({ x: 6, y: -8 });

  return (
    <div
      className="relative mx-auto flex h-[340px] w-full max-w-[440px] select-none items-center justify-center sm:h-[380px]"
      style={{ perspective: "1100px" }}
      onMouseMove={(e) => {
        const r = e.currentTarget.getBoundingClientRect();
        setTilt({
          x: ((e.clientY - r.top) / r.height - 0.5) * -16,
          y: ((e.clientX - r.left) / r.width - 0.5) * 16,
        });
      }}
      onMouseLeave={() => setTilt({ x: 6, y: -8 })}
    >
      {/* Warm soft spotlight */}
      <div
        aria-hidden="true"
        className="genie-pulse absolute h-72 w-72 rounded-full bg-amber-200/35 blur-3xl"
      />

      {/* 3D stage */}
      <div
        className="relative flex h-72 w-72 items-center justify-center transition-transform duration-200 ease-out sm:h-80 sm:w-80"
        style={{
          transformStyle: "preserve-3d",
          transform: `rotateX(${tilt.x}deg) rotateY(${tilt.y}deg)`,
        }}
      >
        {/* Outer dashed spice orbit */}
        <div
          aria-hidden="true"
          className="genie-orbit absolute h-[112%] w-[112%] rounded-full border-2 border-dashed border-white/35"
        />

        {/* Ceramic Bowl Base (extruded shadow ring) */}
        <div
          aria-hidden="true"
          className="absolute h-56 w-56 rounded-full sm:h-64 sm:w-64"
          style={{
            background: "linear-gradient(155deg, #fffdf9 0%, #f1e3d3 55%, #d6beaa 100%)",
            boxShadow:
              "0 34px 55px rgba(27,20,16,0.42), inset 0 -10px 18px rgba(130,82,42,0.22), inset 0 6px 14px rgba(255,255,255,0.9)",
            transform: "translateZ(10px)",
          }}
        />

        {/* Bowl Inner Masala / Ramen-inspired Illustration */}
        <div
          className="relative flex h-44 w-44 items-center justify-center rounded-full sm:h-52 sm:w-52"
          style={{
            background:
              "radial-gradient(circle at 38% 32%, #ffd8a8 0%, #f76707 38%, #c93b00 78%, #6e1a00 100%)",
            boxShadow: "inset 0 10px 26px rgba(66,18,0,0.48), inset 0 -4px 10px rgba(255,232,204,0.3)",
            transform: "translateZ(26px)",
          }}
        >
          {/* Smoky white flame-like steam wisps matching KebabSkewers */}
          <svg
            aria-hidden="true"
            viewBox="0 0 120 48"
            className="pointer-events-none absolute -top-11 left-1/2 h-12 w-28 -translate-x-1/2 overflow-visible"
          >
            <path
              d="M34 44c-6-11 7-18 1-30"
              stroke="rgba(255,248,238,0.62)"
              strokeWidth="3.2"
              strokeLinecap="round"
              fill="none"
              className="genie-steam"
            />
            <path
              d="M60 40c-7-12 7-20 1-34"
              stroke="rgba(255,252,245,0.8)"
              strokeWidth="3.8"
              strokeLinecap="round"
              fill="none"
              className="genie-steam"
              style={{ animationDelay: "0.7s" }}
            />
            <path
              d="M86 44c-5-10 7-18 2-29"
              stroke="rgba(255,248,238,0.58)"
              strokeWidth="3"
              strokeLinecap="round"
              fill="none"
              className="genie-steam"
              style={{ animationDelay: "1.4s" }}
            />
            {/* Tiny smoky white flame curl centered above the slice */}
            <path
              d="M60 46c-5.5 0-8-4.5-6.2-9.2 1-2.5 3.4-4.2 3.8-7.3 2.5 1.9 4.5 4.4 5.4 6.6 1-1.3 1.4-2.8 1.2-4.2 2.9 2.6 4.2 6 3 9.2-1.1 3-3.8 4.9-7.2 4.9z"
              fill="rgba(255,252,245,0.82)"
              className="genie-steam"
              style={{ animationDelay: "0.35s", filter: "blur(0.6px)" }}
            />
          </svg>

          {/* Pizza slice logo artwork (matches GenieOrb3D & icon.svg) */}
          <svg
            aria-hidden="true"
            viewBox="0 0 180 180"
            className="h-[88%] w-[88%] drop-shadow-[0_12px_18px_rgba(66,18,0,0.45)]"
          >
            {/* Melted cheese triangle slice */}
            <path
              d="M38 56 C68 30, 112 30, 142 56 L90 150 Z"
              fill="#ffe066"
              stroke="#fffbf5"
              strokeWidth="6.5"
              strokeLinejoin="round"
            />
            {/* Subtle cheese melt shading */}
            <path
              d="M52 72 C74 58, 106 58, 128 72 L90 140 Z"
              fill="#ffd43b"
              opacity="0.55"
            />
            {/* Toasted golden crust */}
            <path
              d="M36 57 C67 28, 113 28, 144 57 L134 75 C107 52, 73 52, 46 75 Z"
              fill="#d97706"
              stroke="#fffbf5"
              strokeWidth="3.2"
              strokeLinejoin="round"
            />
            <path
              d="M46 53 C71 34, 109 34, 134 53"
              fill="none"
              stroke="#ffec99"
              strokeWidth="3"
              strokeLinecap="round"
              opacity="0.72"
            />
            {/* Tomato / pepperoni toppings */}
            <circle cx="77" cy="86" r="10.5" fill="#e03131" />
            <circle cx="73.5" cy="82.5" r="2.6" fill="#ffa8a8" opacity="0.65" />
            <circle cx="107" cy="96" r="10" fill="#e03131" />
            <circle cx="103.8" cy="92.8" r="2.4" fill="#ffa8a8" opacity="0.65" />
            <circle cx="90" cy="121" r="8" fill="#e03131" />
            <circle cx="87.5" cy="118.5" r="2" fill="#ffa8a8" opacity="0.65" />
            {/* Fresh basil leaves */}
            <ellipse
              cx="96"
              cy="75"
              rx="10.5"
              ry="5.5"
              fill="#2b8a3e"
              transform="rotate(-18 96 75)"
            />
            <ellipse
              cx="74"
              cy="112"
              rx="7.5"
              ry="4"
              fill="#37b24d"
              transform="rotate(24 74 112)"
            />
            {/* Paneer cubes */}
            <rect
              x="66"
              y="98"
              width="13"
              height="13"
              rx="3"
              fill="#fff9db"
              stroke="#f59f00"
              strokeWidth="1.4"
              transform="rotate(14 72.5 104.5)"
            />
            <rect
              x="98"
              y="107"
              width="10.5"
              height="10.5"
              rx="2.6"
              fill="#fff9db"
              stroke="#f59f00"
              strokeWidth="1.2"
              transform="rotate(-16 103.2 112.2)"
            />
          </svg>
        </div>

        {/* Floating chip 1: Allergen-safe */}
        <div
          className="genie-chip-bob absolute left-0 top-4 z-20 flex items-center gap-2 rounded-2xl border border-white/80 bg-white/95 px-3 py-2 text-xs font-semibold text-[#1f1a17] shadow-xl backdrop-blur sm:-left-10 sm:top-5"
          style={{ transform: "translateZ(58px)" }}
        >
          <span className="inline-flex h-5 w-5 items-center justify-center rounded-full bg-[#ebfbee] text-[11px] font-bold text-[#2b8a3e]">
            ✓
          </span>
          <span>No peanuts</span>
        </div>

        {/* Floating chip 2: Price & ETA */}
        <div
          className="genie-chip-bob absolute right-0 top-1/2 z-20 flex items-center gap-2 rounded-2xl border border-white/80 bg-white/95 px-3 py-2 text-xs font-semibold text-[#1f1a17] shadow-xl backdrop-blur sm:-right-12"
          style={{ transform: "translateY(-50%) translateZ(66px)", animationDelay: "1.1s" }}
        >
          <span aria-hidden="true">🌶</span>
          <span className="font-mono-code">≤ ₹300 · 22m</span>
        </div>

        {/* Floating chip 3: MCP Tool */}
        <div
          className="genie-chip-bob absolute -bottom-3 left-1/2 z-20 flex -translate-x-1/2 items-center gap-2 whitespace-nowrap rounded-2xl border border-white/20 bg-[#1b1410]/95 px-3.5 py-2 text-[11px] font-medium text-white shadow-2xl backdrop-blur"
          style={{ transform: "translateX(-50%) translateZ(54px)", animationDelay: "2s" }}
        >
          <span className="h-2 w-2 rounded-full bg-[#51cf66]" aria-hidden="true" />
          <span className="font-mono-code">preview_order → 2-step &gt; ₹2k</span>
        </div>
      </div>
    </div>
  );
}
