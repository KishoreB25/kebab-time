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

          {/* Full round pizza artwork filling the 3D ceramic plate */}
          <svg
            aria-hidden="true"
            viewBox="0 0 180 180"
            className="h-[96%] w-[96%] drop-shadow-[0_10px_18px_rgba(66,18,0,0.45)]"
          >
            <defs>
              <radialGradient id="hero-pizza-crust" cx="38%" cy="32%" r="72%">
                <stop offset="0%" stopColor="#f59f00" />
                <stop offset="68%" stopColor="#d97706" />
                <stop offset="100%" stopColor="#9c4200" />
              </radialGradient>
              <radialGradient id="hero-pizza-cheese" cx="40%" cy="34%" r="70%">
                <stop offset="0%" stopColor="#fff3bf" />
                <stop offset="55%" stopColor="#ffe066" />
                <stop offset="100%" stopColor="#f59f00" />
              </radialGradient>
            </defs>

            {/* Outer toasted golden crust */}
            <circle
              cx="90"
              cy="90"
              r="78"
              fill="url(#hero-pizza-crust)"
              stroke="#fffbf5"
              strokeWidth="3.5"
            />
            {/* Soft top-left crust sheen */}
            <path
              d="M32 62 A68 68 0 0 1 118 28"
              fill="none"
              stroke="#ffec99"
              strokeWidth="4"
              strokeLinecap="round"
              opacity="0.55"
            />
            {/* Toasted wood-fired crust blisters */}
            <circle cx="48" cy="40" r="3" fill="#7c2d12" opacity="0.45" />
            <circle cx="122" cy="30" r="3.4" fill="#7c2d12" opacity="0.4" />
            <circle cx="154" cy="74" r="2.8" fill="#7c2d12" opacity="0.42" />
            <circle cx="144" cy="134" r="3.2" fill="#7c2d12" opacity="0.45" />
            <circle cx="86" cy="160" r="3" fill="#7c2d12" opacity="0.42" />
            <circle cx="30" cy="126" r="2.8" fill="#7c2d12" opacity="0.42" />
            <circle cx="22" cy="76" r="2.6" fill="#7c2d12" opacity="0.38" />

            {/* Rich tomato sauce rim */}
            <circle cx="90" cy="90" r="64" fill="#c92a2a" />

            {/* Melted mozzarella cheese base */}
            <circle cx="90" cy="90" r="60" fill="url(#hero-pizza-cheese)" />

            {/* 8-slice cut lines */}
            <g stroke="#d97706" strokeWidth="1.9" opacity="0.48">
              <line x1="90" y1="30" x2="90" y2="150" />
              <line x1="30" y1="90" x2="150" y2="90" />
              <line x1="47.6" y1="47.6" x2="132.4" y2="132.4" />
              <line x1="132.4" y1="47.6" x2="47.6" y2="132.4" />
            </g>

            {/* Tomato / pepperoni toppings */}
            {[
              [90, 50, 8.5],
              [122, 62, 8.2],
              [130, 96, 8.2],
              [114, 126, 8.5],
              [80, 132, 8],
              [52, 114, 8.4],
              [50, 78, 8.2],
              [66, 56, 7.6],
              [92, 84, 7.8],
            ].map(([cx, cy, r], i) => (
              <g key={i}>
                <circle cx={cx} cy={cy} r={r} fill="#e03131" />
                <circle cx={cx - 2.6} cy={cy - 2.6} r={r * 0.25} fill="#ffa8a8" opacity="0.65" />
              </g>
            ))}

            {/* Roasted golden paneer cubes */}
            {[
              [78, 66, 14],
              [106, 70, -18],
              [112, 102, 22],
              [88, 110, -12],
              [66, 94, 18],
              [64, 122, -24],
            ].map(([x, y, rot], i) => (
              <rect
                key={i}
                x={x - 5.5}
                y={y - 5.5}
                width="11"
                height="11"
                rx="2.6"
                fill="#fff9db"
                stroke="#f59f00"
                strokeWidth="1.2"
                transform={`rotate(${rot} ${x} ${y})`}
              />
            ))}

            {/* Fresh green basil leaves */}
            {[
              [104, 48, -22, "#2b8a3e"],
              [134, 78, 32, "#37b24d"],
              [128, 112, -16, "#2b8a3e"],
              [98, 134, 20, "#37b24d"],
              [56, 100, -28, "#2b8a3e"],
              [58, 66, 26, "#37b24d"],
              [80, 92, -14, "#2b8a3e"],
              [104, 88, 22, "#37b24d"],
            ].map(([cx, cy, rot, fill], i) => (
              <ellipse
                key={i}
                cx={cx as number}
                cy={cy as number}
                rx="7.5"
                ry="3.9"
                fill={fill as string}
                transform={`rotate(${rot} ${cx} ${cy})`}
              />
            ))}

            {/* Tiny herb / chili speckles */}
            <circle cx="96" cy="64" r="1.6" fill="#2b8a3e" opacity="0.85" />
            <circle cx="118" cy="84" r="1.5" fill="#c92a2a" opacity="0.75" />
            <circle cx="72" cy="110" r="1.6" fill="#2b8a3e" opacity="0.85" />
            <circle cx="90" cy="120" r="1.4" fill="#fff9db" opacity="0.9" />
            <circle cx="62" cy="82" r="1.5" fill="#c92a2a" opacity="0.7" />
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
