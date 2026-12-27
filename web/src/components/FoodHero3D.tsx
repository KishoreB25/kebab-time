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
          {/* Rising steam wisps */}
          <div aria-hidden="true" className="pointer-events-none absolute -top-9 flex gap-3">
            <span className="genie-steam h-8 w-1.5 rounded-full bg-white/55 blur-[2px]" />
            <span
              className="genie-steam h-10 w-2 rounded-full bg-white/60 blur-[2px]"
              style={{ animationDelay: "0.7s" }}
            />
            <span
              className="genie-steam h-7 w-1.5 rounded-full bg-white/45 blur-[2px]"
              style={{ animationDelay: "1.4s" }}
            />
          </div>

          {/* Stylized overhead garnishes SVG (pure vector, zero external image risk) */}
          <svg
            aria-hidden="true"
            viewBox="0 0 180 180"
            className="h-[88%] w-[88%] drop-shadow-md"
          >
            {/* Golden spiced rice / noodle swirl */}
            <path
              d="M36 96c20-26 52-30 82-12 18 11 26 26 20 40"
              fill="none"
              stroke="#ffe8cc"
              strokeWidth="12"
              strokeLinecap="round"
              opacity="0.88"
            />
            <path
              d="M44 114c22-18 48-20 74-6"
              fill="none"
              stroke="#ffd43b"
              strokeWidth="8"
              strokeLinecap="round"
              opacity="0.9"
            />
            {/* Paneer / tofu cubes */}
            <rect x="52" y="54" width="24" height="22" rx="6" fill="#fff9db" transform="rotate(-14 64 65)" />
            <rect x="78" y="42" width="22" height="20" rx="6" fill="#fff3bf" transform="rotate(11 89 52)" />
            <rect x="108" y="58" width="21" height="19" rx="5" fill="#fff9db" transform="rotate(-6 118 67)" />
            {/* Fresh green herbs / coriander leaves */}
            <ellipse cx="66" cy="96" rx="9" ry="5" fill="#2b8a3e" transform="rotate(-25 66 96)" />
            <ellipse cx="118" cy="92" rx="10" ry="5" fill="#37b24d" transform="rotate(28 118 92)" />
            <ellipse cx="94" cy="118" rx="8" ry="4.5" fill="#2b8a3e" transform="rotate(-12 94 118)" />
            {/* Crisp chili & lime wedges */}
            <circle cx="96" cy="82" r="14" fill="#ffe066" />
            <circle cx="96" cy="82" r="10.5" fill="#fff9db" />
            <path d="M96 71.5v21M85.5 82h21" stroke="#fab005" strokeWidth="1.8" />
            <circle cx="132" cy="110" r="5" fill="#e03131" />
            <circle cx="56" cy="122" r="4.5" fill="#f59f00" />
            {/* Roasted sesame speckles */}
            <circle cx="72" cy="76" r="1.8" fill="#fff" opacity="0.9" />
            <circle cx="114" cy="116" r="1.8" fill="#fff" opacity="0.9" />
            <circle cx="88" cy="64" r="1.6" fill="#fff" opacity="0.85" />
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
