"use client";

/**
 * Playful 3-skewer kebab & tikka illustration (chicken, golden paneer, crisp greens & lettuce).
 * Pure inline SVG for instant SSR and crisp rendering at any DPI.
 */
export function KebabSkewers() {
  const skewers = [
    {
      rotate: -18,
      x: 56,
      y: 28,
      delay: "0s",
      label: "Smoky chicken",
      chunks: [
        { type: "chicken", fill: "#b84314", stroke: "#6e2107" },
        { type: "green", fill: "#2f9e44", stroke: "#1b5e20" },
        { type: "paneer", fill: "#fff3bf", stroke: "#d99a1e" },
        { type: "lettuce", fill: "#51cf66", stroke: "#2b8a3e" },
        { type: "chicken", fill: "#c94b16", stroke: "#6e2107" },
      ],
    },
    {
      rotate: 0,
      x: 150,
      y: 16,
      delay: "0.4s",
      label: "Paneer tikka",
      chunks: [
        { type: "paneer", fill: "#fff9db", stroke: "#e09f24" },
        { type: "lettuce", fill: "#40c057", stroke: "#2b8a3e" },
        { type: "chicken", fill: "#a6360c", stroke: "#5c1b04" },
        { type: "green", fill: "#37b24d", stroke: "#1b5e20" },
        { type: "paneer", fill: "#ffe8a1", stroke: "#d99a1e" },
      ],
    },
    {
      rotate: 18,
      x: 244,
      y: 28,
      delay: "0.8s",
      label: "Garden greens",
      chunks: [
        { type: "green", fill: "#37b24d", stroke: "#1b5e20" },
        { type: "chicken", fill: "#c2410c", stroke: "#6e2107" },
        { type: "lettuce", fill: "#69db7c", stroke: "#2b8a3e" },
        { type: "paneer", fill: "#fff3bf", stroke: "#e09f24" },
        { type: "chicken", fill: "#b84314", stroke: "#6e2107" },
      ],
    },
  ];

  return (
    <div className="relative mx-auto flex w-full max-w-[360px] select-none items-center justify-center">
      {/* Subtle warm charcoal grill glow */}
      <div
        aria-hidden="true"
        className="genie-pulse absolute bottom-3 h-20 w-64 rounded-full bg-[#e8590c]/30 blur-2xl"
      />
      <svg
        viewBox="0 0 360 220"
        className="relative h-auto w-full drop-shadow-[0_14px_24px_rgba(0,0,0,0.35)]"
        role="img"
        aria-label="Three sizzling kebab and tikka skewers with chicken, paneer, and crisp greens"
      >
        {/* Warm steam wisps */}
        <path
          d="M118 36c-5-10 6-18 1-28"
          stroke="rgba(255,232,204,0.45)"
          strokeWidth="3"
          strokeLinecap="round"
          fill="none"
          className="genie-steam"
        />
        <path
          d="M182 28c-6-10 6-16 0-26"
          stroke="rgba(255,232,204,0.55)"
          strokeWidth="3.5"
          strokeLinecap="round"
          fill="none"
          className="genie-steam"
          style={{ animationDelay: "0.9s" }}
        />
        <path
          d="M242 36c-4-9 6-17 1-26"
          stroke="rgba(255,232,204,0.4)"
          strokeWidth="3"
          strokeLinecap="round"
          fill="none"
          className="genie-steam"
          style={{ animationDelay: "1.6s" }}
        />

        {/* Three skewers */}
        {skewers.map((sk) => (
          <g key={sk.label} transform={`translate(${sk.x + 30}, ${sk.y + 88}) rotate(${sk.rotate})`}>
            {/* Bamboo/steel stick */}
            <rect x="-2.5" y="-92" width="5" height="196" rx="2.5" fill="#d9c6b0" />
            <rect x="-1" y="-92" width="2" height="196" rx="1" fill="#f8efe3" opacity="0.7" />
            {/* Pointed tip */}
            <polygon points="-2.5,-92 2.5,-92 0,-104" fill="#d9c6b0" />

            {/* Stacked chunks */}
            {sk.chunks.map((chunk, idx) => {
              const cy = -60 + idx * 29;
              if (chunk.type === "chicken") {
                return (
                  <g key={idx}>
                    <rect
                      x="-20"
                      y={cy - 12}
                      width="40"
                      height="24"
                      rx="10"
                      fill={chunk.fill}
                      stroke={chunk.stroke}
                      strokeWidth="1.5"
                    />
                    {/* Char grill marks */}
                    <path
                      d={`M-11 ${cy - 6}h8M4 ${cy + 5}h9`}
                      stroke="#3b1203"
                      strokeWidth="2.5"
                      strokeLinecap="round"
                      opacity="0.65"
                    />
                    <ellipse cx="-6" cy={cy - 5} rx="7" ry="2.5" fill="#ffa94d" opacity="0.3" />
                  </g>
                );
              }
              if (chunk.type === "paneer") {
                return (
                  <g key={idx}>
                    <rect
                      x="-18"
                      y={cy - 11}
                      width="36"
                      height="22"
                      rx="6"
                      fill={chunk.fill}
                      stroke={chunk.stroke}
                      strokeWidth="1.8"
                    />
                    {/* Roasted tikka edge dots */}
                    <circle cx="-10" cy={cy + 4} r="2.2" fill="#e8590c" opacity="0.6" />
                    <circle cx="9" cy={cy - 4} r="2" fill="#c94b16" opacity="0.55" />
                    <rect x="-12" y={cy - 8} width="16" height="4" rx="2" fill="#ffffff" opacity="0.7" />
                  </g>
                );
              }
              if (chunk.type === "green") {
                return (
                  <g key={idx}>
                    <rect
                      x="-19"
                      y={cy - 8}
                      width="38"
                      height="16"
                      rx="8"
                      fill={chunk.fill}
                      stroke={chunk.stroke}
                      strokeWidth="1.5"
                    />
                    <ellipse cx="-6" cy={cy - 2} rx="7" ry="2" fill="#b2f2bb" opacity="0.5" />
                  </g>
                );
              }
              // Ruffled lettuce leaf
              return (
                <path
                  key={idx}
                  d={`M-23 ${cy + 2} Q-14 ${cy - 10} -4 ${cy - 4} Q4 ${cy - 12} 12 ${cy - 4} Q22 ${cy - 8} 23 ${cy + 2} Q14 ${cy + 10} 4 ${cy + 5} Q-6 ${cy + 11} -16 ${cy + 5} Z`}
                  fill={chunk.fill}
                  stroke={chunk.stroke}
                  strokeWidth="1.4"
                />
              );
            })}

            {/* Handle ring */}
            <circle cx="0" cy="106" r="5" fill="none" stroke="#d9c6b0" strokeWidth="2.5" />
          </g>
        ))}

        {/* Sizzling plate base shadow */}
        <ellipse cx="180" cy="204" rx="128" ry="10" fill="rgba(0,0,0,0.4)" />
      </svg>
    </div>
  );
}
