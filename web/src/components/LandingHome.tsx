"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { FoodHero3D } from "./FoodHero3D";
import { GenieOrb3D } from "./GenieOrb3D";
import { KebabSkewers } from "./KebabSkewers";
import { SmoothScroll } from "./SmoothScroll";
import { API_BASE_URL } from "@/lib/api";

const CITIES = [
  { name: "Bengaluru", meta: "20 restaurants · South Indian, Desserts, Chinese" },
  { name: "Mumbai", meta: "20 restaurants · Biryani, Healthy, Seafood" },
  { name: "Delhi", meta: "20 restaurants · North Indian, Street Food, Desserts" },
  { name: "Hyderabad", meta: "20 restaurants · Biryani, South Indian, Healthy" },
  { name: "Chennai", meta: "20 restaurants · Biryani, Seafood, South Indian" },
  { name: "Pune", meta: "20 restaurants · Chinese, Desserts, North Indian" },
];

const QUICK_PROMPTS = [
  "Spicy veg under ₹300, no peanuts",
  "Jain gluten-free lunch",
  "Chicken biryani for two",
];

const MCP_SNIPPET = `{
  "mcpServers": {
    "twiggy-genie": {
      "command": "npx",
      "args": [
        "-y", "mcp-remote",
        "${API_BASE_URL}/mcp",
        "--header", "Authorization: Bearer YOUR_TOKEN"
      ]
    }
  }
}`;

export function LandingHome() {
  const router = useRouter();
  const [prompt, setPrompt] = useState("");
  const [copied, setCopied] = useState(false);

  function launchPrompt(raw: string) {
    const text = raw.trim();
    if (text && typeof window !== "undefined") {
      window.sessionStorage.setItem("twiggy_pending_prompt", text);
    }
    router.push("/login");
  }

  async function copyConfig() {
    await navigator.clipboard.writeText(MCP_SNIPPET);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--text)]">
      <SmoothScroll />
      {/* Sticky header (Uber Eats clean pill style) */}
      <header className="sticky top-0 z-30 border-b border-[var(--border)]/80 bg-[var(--surface)]/95 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <Link href="/" className="flex items-center gap-2.5">
            <GenieOrb3D size="mini" />
            <span className="font-display text-lg font-extrabold tracking-tight text-[var(--text)]">
              Twiggy <span className="text-[var(--primary)]">Genie</span>
            </span>
          </Link>

          <nav className="hidden items-center gap-6 text-sm font-medium text-[var(--muted)] md:flex">
            <a href="#how" className="transition hover:text-[var(--text)]">
              How it works
            </a>
            <a href="#mcp" className="transition hover:text-[var(--text)]">
              MCP Tools
            </a>
            <a href="#cities" className="transition hover:text-[var(--text)]">
              Cities
            </a>
          </nav>

          <div className="flex items-center gap-2">
            <Link
              href="/login?mode=login"
              className="rounded-full border border-[var(--border)] bg-[var(--surface)] px-4 py-2 text-xs font-semibold text-[var(--text)] transition hover:bg-[var(--surface-warm)]"
            >
              Log in
            </Link>
            <Link
              href="/login"
              className="rounded-full bg-[var(--espresso)] px-4 py-2 text-xs font-semibold text-white transition hover:opacity-90"
            >
              Sign up
            </Link>
          </div>
        </div>
      </header>

      {/* Saffron Hero Band (Just Eat bold warmth + interactive 3D bowl diorama) */}
      <section className="hero-saffron-bg relative overflow-hidden text-white">
        <div className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-10 px-4 py-14 sm:px-6 lg:grid-cols-12 lg:py-20">
          <div className="lg:col-span-6">
            <div className="inline-flex items-center gap-2 rounded-full border border-white/25 bg-black/15 px-3 py-1 text-xs font-semibold backdrop-blur">
              <span className="h-2 w-2 rounded-full bg-[#69db7c]" aria-hidden="true" />
              Remote MCP · 8 Typed Tools · Guardrails in Code
            </div>

            <h1 className="font-display mt-5 text-4xl font-extrabold leading-[1.08] tracking-tight sm:text-5xl">
              Order safe food from any AI assistant.
            </h1>

            <p className="mt-4 max-w-lg text-base leading-relaxed text-white/90 sm:text-lg">
              Say what you crave in English or Hinglish. Diets, allergens, hard spending caps, and
              two-step confirmations above ₹2,000 are enforced in Postgres, never only in prompts.
            </p>

            {/* Just Eat–style pill prompt bar */}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                launchPrompt(prompt);
              }}
              className="mt-7 flex max-w-xl items-center rounded-full bg-[var(--espresso)] p-1.5 shadow-2xl"
            >
              <input
                type="text"
                value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
                placeholder="Ask Genie: spicy veg under ₹300, no peanuts…"
                className="min-w-0 flex-1 bg-transparent px-4 py-2.5 text-sm text-white placeholder:text-white/55 focus:outline-none"
              />
              <button
                type="submit"
                className="shrink-0 rounded-full bg-[var(--primary)] px-5 py-2.5 text-sm font-bold text-white transition hover:bg-[var(--primary-hover)]"
              >
                Try Genie
              </button>
            </form>

            <div className="mt-4 flex flex-wrap gap-2">
              {QUICK_PROMPTS.map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => launchPrompt(q)}
                  className="rounded-full border border-white/25 bg-white/10 px-3 py-1.5 text-xs font-medium text-white backdrop-blur transition hover:bg-white/20"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>

          <div className="lg:col-span-6">
            <FoodHero3D />
          </div>
        </div>
      </section>

      {/* Espresso-dark 3-step strip (Just Eat layout rhythm) */}
      <section id="how" className="bg-[var(--espresso)] py-14 text-white">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="text-center">
            <p className="text-xs font-semibold uppercase tracking-widest text-white/60">
              How it works
            </p>
            <h2 className="font-display mt-2 text-3xl font-extrabold text-[var(--accent)]">
              Safe ordering in three steps.
            </h2>
          </div>

          <div className="mt-10 grid gap-8 md:grid-cols-3">
            {[
              {
                icon: "🛡️",
                title: "Set diet & allergens once",
                desc: "Veg, Jain, eggetarian, or non-veg with 7 strict allergen blocks and a default budget.",
              },
              {
                icon: "⚡",
                title: "Chat or connect over /mcp",
                desc: "Order in Twiggy Genie chat, Claude Desktop, Cursor, or MCP Inspector with the same rules.",
              },
              {
                icon: "✓",
                title: "Preview & confirm atomically",
                desc: "Single-use confirmation IDs bound to your exact cart hash, and double-checked above ₹2,000.",
              },
            ].map((step) => (
              <div key={step.title} className="text-center">
                <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl border border-white/15 bg-white/5 text-2xl">
                  <span aria-hidden="true">{step.icon}</span>
                </div>
                <h3 className="font-display mt-4 text-base font-bold text-white">{step.title}</h3>
                <p className="mx-auto mt-1.5 max-w-xs text-sm text-white/70">{step.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Interactive MCP & Safety Trace Showcase (Foodhub + Glama MCP inspired) */}
      <section id="mcp" className="border-b border-[var(--border)] bg-[#f4efe6] py-16">
        <div className="mx-auto grid max-w-6xl grid-cols-1 items-center gap-10 px-4 sm:px-6 lg:grid-cols-2">
          {/* Mock 3D floating trace card */}
          <div className="rounded-[24px] border border-[var(--border)] bg-[var(--surface)] p-5 shadow-xl">
            <div className="flex items-center justify-between border-b border-[var(--border)] pb-3">
              <div className="flex items-center gap-2">
                <span className="h-2.5 w-2.5 rounded-full bg-[#ff6b6b]" />
                <span className="h-2.5 w-2.5 rounded-full bg-[#fcc419]" />
                <span className="h-2.5 w-2.5 rounded-full bg-[#51cf66]" />
                <span className="font-mono-code ml-2 text-xs font-semibold text-[var(--muted)]">
                  POST /mcp · Streamable HTTP
                </span>
              </div>
              <span className="rounded-full bg-[#ebfbee] px-2.5 py-0.5 text-[11px] font-semibold text-[var(--success)]">
                8 tools
              </span>
            </div>

            <div className="mt-4 space-y-2.5 text-xs">
              <div className="flex items-center justify-between rounded-xl border border-[#b2f2bb] bg-[#ebfbee] px-3.5 py-2.5">
                <span className="font-mono-code font-semibold text-[var(--text)]">
                  ▸ search_restaurants(min_spice=3, max_price=300)
                </span>
                <span className="font-mono-code text-[11px] font-semibold text-[var(--success)]">
                  ✓ ok
                </span>
              </div>
              <div className="flex items-center justify-between rounded-xl border border-[#ffc9c9] bg-[#fff5f5] px-3.5 py-2.5">
                <span className="font-mono-code font-semibold text-[var(--text)]">
                  ▸ add_to_cart(dish_id=&quot;peanut_dish&quot;)
                </span>
                <span className="font-mono-code text-[11px] font-semibold text-[var(--danger)]">
                  ✕ BLOCKED
                </span>
              </div>
              <div className="flex items-center justify-between rounded-xl border border-[#b2f2bb] bg-[#ebfbee] px-3.5 py-2.5">
                <span className="font-mono-code font-semibold text-[var(--text)]">
                  ▸ preview_order(max_total=300)
                </span>
                <span className="font-mono-code text-[11px] font-semibold text-[var(--success)]">
                  ✓ TTL 5:00
                </span>
              </div>
              <div className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-[11px] text-[var(--muted)]">
                <strong className="text-[var(--text)]">Injection defense:</strong> all 8 malicious
                restaurant descriptions are never selected in SQL, API, MCP, or LLM prompts.
              </div>
            </div>
          </div>

          {/* Right MCP copyable config */}
          <div>
            <span className="font-mono-code rounded-full bg-[var(--surface)] px-3 py-1 text-xs font-semibold text-[var(--primary)] shadow-xs">
              Built for AI assistants
            </span>
            <h2 className="font-display mt-4 text-3xl font-extrabold tracking-tight text-[var(--text)]">
              Connect Claude Desktop, Cursor, or MCP Inspector in seconds.
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-[var(--muted)]">
              Create a per-user bearer token from your profile page (stored only as a SHA-256 hash)
              and paste this config into your MCP client.
            </p>

            <div className="mt-5 rounded-2xl border border-[#2d2520] bg-[var(--espresso)] p-4 text-white shadow-lg">
              <div className="mb-2 flex items-center justify-between">
                <span className="font-mono-code text-[11px] text-white/60">mcp.json</span>
                <button
                  type="button"
                  onClick={copyConfig}
                  className="rounded-lg bg-white/10 px-2.5 py-1 text-[11px] font-semibold text-white transition hover:bg-white/20"
                >
                  {copied ? "Copied!" : "Copy snippet"}
                </button>
              </div>
              <pre className="font-mono-code overflow-x-auto text-[11px] leading-relaxed text-[#ffd8a8]">
                {MCP_SNIPPET}
              </pre>
            </div>
          </div>
        </div>
      </section>

      {/* Uber Eats–style 3-column audience cards */}
      <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <div className="grid gap-5 md:grid-cols-3">
          {[
            {
              tag: "Diners",
              title: "Chat naturally, stay strictly safe",
              desc: "Multi-turn edits like 'make it two' or 'swap the paneer for something less spicy' with visible tool traces.",
              href: "/login",
              cta: "Start ordering →",
            },
            {
              tag: "MCP Clients",
              title: "Remote Streamable HTTP server",
              desc: "8 strongly typed Pydantic tools over stateless HTTP, authenticated strictly by per-user bearer tokens.",
              href: "/profile",
              cta: "Manage MCP tokens →",
            },
            {
              tag: "Safety First",
              title: "Defense-in-depth in Postgres",
              desc: "Tighten-only caps survive restaurant swaps; atomic single-use confirmation IDs stop replay races.",
              href: "#mcp",
              cta: "Inspect guardrails →",
            },
          ].map((card) => (
            <div
              key={card.title}
              className="flex flex-col rounded-[18px] border border-[var(--border)] bg-[var(--surface)] p-6 shadow-xs transition hover:-translate-y-0.5 hover:shadow-md"
            >
              <span className="font-mono-code w-fit rounded-full bg-[var(--surface-warm)] px-2.5 py-0.5 text-[11px] font-semibold text-[var(--primary)]">
                {card.tag}
              </span>
              <h3 className="font-display mt-3 text-lg font-bold text-[var(--text)]">
                {card.title}
              </h3>
              <p className="mt-2 flex-1 text-sm text-[var(--muted)]">{card.desc}</p>
              <Link
                href={card.href}
                className="mt-4 text-xs font-bold text-[var(--primary)] hover:underline"
              >
                {card.cta}
              </Link>
            </div>
          ))}
        </div>
      </section>

      {/* 6-City Quick-Start Grid (Uber Eats city directory rhythm) */}
      <section id="cities" className="border-t border-[var(--border)] bg-[var(--surface)] py-14">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="flex flex-wrap items-end justify-between gap-2">
            <div>
              <h2 className="font-display text-2xl font-extrabold text-[var(--text)]">
                Live across 6 Indian cities
              </h2>
              <p className="mt-1 text-sm text-[var(--muted)]">
                120 restaurants · 3,000 dishes · 9 closed restaurants blocked automatically.
              </p>
            </div>
          </div>

          <div className="mt-7 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {CITIES.map((city) => (
              <Link
                key={city.name}
                href={`/login?city=${encodeURIComponent(city.name)}`}
                className="flex items-center justify-between rounded-[14px] border border-[var(--border)] bg-[var(--bg)] px-4 py-3.5 transition hover:border-[var(--primary)] hover:bg-[#fff4e6]"
              >
                <div>
                  <div className="font-display text-sm font-bold text-[var(--text)]">
                    {city.name}
                  </div>
                  <div className="text-[11px] text-[var(--muted)]">{city.meta}</div>
                </div>
                <span aria-hidden="true" className="text-sm font-bold text-[var(--primary)]">
                  →
                </span>
              </Link>
            ))}
          </div>
        </div>
      </section>

      {/* Playful Kebab Time finale band */}
      <section className="hero-saffron-bg border-t border-white/10 py-14 text-white">
        <div className="mx-auto grid max-w-5xl grid-cols-1 items-center gap-8 px-4 sm:px-6 md:grid-cols-2">
          <KebabSkewers />
          <div className="text-center md:text-left">
            <span className="font-mono-code inline-flex items-center gap-1.5 rounded-full border border-white/25 bg-black/15 px-3 py-1 text-[11px] font-semibold">
              <span aria-hidden="true">🔥</span> kebab-time
            </span>
            <h2 className="font-display mt-3 text-4xl font-extrabold tracking-tight sm:text-5xl">
              Kebab time.
            </h2>
            <p className="mx-auto mt-3 max-w-sm text-sm leading-relaxed text-white/90 md:mx-0">
              Chicken tikka, golden paneer, and crisp greens straight off the grill. Tell Genie what
              goes on your skewer and keep every allergen off it.
            </p>
            <div className="mt-5 flex flex-wrap items-center justify-center gap-3 md:justify-start">
              <button
                type="button"
                onClick={() => launchPrompt("Order smoky tandoori or paneer tikka under ₹350")}
                className="inline-flex items-center gap-2 rounded-full bg-[var(--espresso)] px-6 py-3 text-sm font-bold text-white shadow-lg transition hover:scale-[1.02] hover:opacity-95"
              >
                Order smoky tikka →
              </button>
              <a
                href="https://github.com/KishoreB25/kebab-time"
                target="_blank"
                rel="noopener noreferrer"
                aria-label="View kebab-time repository on GitHub"
                title="View on GitHub"
                className="inline-flex h-11 w-11 items-center justify-center rounded-full border border-white/30 bg-[var(--espresso)]/75 text-white shadow-lg backdrop-blur transition hover:scale-[1.05] hover:border-[var(--accent)] hover:bg-[var(--espresso)] hover:text-[var(--accent)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
              >
                <svg
                  width="18"
                  height="18"
                  viewBox="0 0 24 24"
                  fill="currentColor"
                  aria-hidden="true"
                >
                  <path d="M12 .5C5.65.5.5 5.65.5 12c0 5.08 3.29 9.39 7.86 10.91.57.1.78-.25.78-.55 0-.27-.01-1.17-.02-2.13-3.2.7-3.88-1.36-3.88-1.36-.52-1.33-1.28-1.69-1.28-1.69-1.05-.72.08-.7.08-.7 1.16.08 1.77 1.19 1.77 1.19 1.03 1.77 2.7 1.26 3.36.96.1-.75.4-1.26.73-1.55-2.55-.29-5.24-1.28-5.24-5.68 0-1.25.45-2.28 1.19-3.08-.12-.29-.52-1.46.11-3.04 0 0 .97-.31 3.17 1.18a11 11 0 0 1 5.77 0c2.2-1.49 3.17-1.18 3.17-1.18.63 1.58.23 2.75.11 3.04.74.8 1.19 1.83 1.19 3.08 0 4.41-2.69 5.39-5.25 5.67.41.36.78 1.06.78 2.14 0 1.55-.01 2.8-.01 3.18 0 .31.21.66.79.55A11.51 11.51 0 0 0 23.5 12C23.5 5.65 18.35.5 12 .5z" />
                </svg>
              </a>
            </div>
          </div>
        </div>
      </section>

      {/* Clean Espresso Footer */}
      <footer className="bg-[var(--espresso)] py-8 text-white/75">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 text-xs sm:px-6">
          <div className="flex items-center gap-2">
            <GenieOrb3D size="mini" />
            <span className="font-display font-bold text-white">Twiggy Genie</span>
            <span className="text-white/40">· India AI Open Round 2</span>
          </div>
          <div className="flex items-center gap-4">
            <Link href="/login" className="hover:text-white">
              Sign in
            </Link>
            <Link href="/profile" className="hover:text-white">
              MCP Tokens
            </Link>
            <span className="font-mono-code text-white/50">Apache 2.0</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
