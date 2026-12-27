"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { GenieOrb3D } from "@/components/GenieOrb3D";
import { ApiError, login, setStoredToken, signup } from "@/lib/api";
import type { City, Diet } from "@/lib/types";

const CITIES: City[] = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];
const DIETS: Diet[] = ["veg", "jain", "eggetarian", "nonveg"];

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "signup">("signup");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [city, setCity] = useState<City>("Bengaluru");
  const [diet, setDiet] = useState<Diet>("veg");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      if (mode === "login") {
        const res = await login(email, password);
        setStoredToken(res.token);
        router.push("/");
      } else {
        const res = await signup({
          email,
          password,
          city,
          diet,
          allergens: [],
          budget: 500,
        });
        setStoredToken(res.token);
        router.push("/onboarding");
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not authenticate");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="grid min-h-screen grid-cols-1 bg-[var(--bg)] lg:grid-cols-2">
      {/* Left auth form */}
      <section className="flex flex-col justify-center px-6 py-12 sm:px-12 lg:px-16">
        <div className="mx-auto w-full max-w-md">
          <div className="flex items-center gap-3">
            <GenieOrb3D size="mini" state={loading ? "thinking" : "idle"} />
            <div>
              <h1 className="text-xl font-bold tracking-tight text-[var(--text)]">
                Twiggy Genie
              </h1>
              <p className="text-xs text-[var(--muted)]">
                Safe food ordering over remote MCP
              </p>
            </div>
          </div>

          <div className="mt-8 inline-flex rounded-[12px] border border-[var(--border)] bg-[var(--surface)] p-1">
            <button
              type="button"
              onClick={() => {
                setMode("signup");
                setError(null);
              }}
              className={`rounded-[8px] px-4 py-1.5 text-xs font-semibold transition ${
                mode === "signup"
                  ? "bg-[var(--primary)] text-white"
                  : "text-[var(--muted)] hover:text-[var(--text)]"
              }`}
            >
              Sign up
            </button>
            <button
              type="button"
              onClick={() => {
                setMode("login");
                setError(null);
              }}
              className={`rounded-[8px] px-4 py-1.5 text-xs font-semibold transition ${
                mode === "login"
                  ? "bg-[var(--primary)] text-white"
                  : "text-[var(--muted)] hover:text-[var(--text)]"
              }`}
            >
              Log in
            </button>
          </div>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <div>
              <label htmlFor="email" className="block text-xs font-medium text-[var(--text)]">
                Email
              </label>
              <input
                id="email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                className="mt-1 w-full rounded-[12px] border border-[var(--border)] bg-[var(--surface)] px-3.5 py-2.5 text-sm text-[var(--text)] focus:border-[var(--primary)] focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="password" className="block text-xs font-medium text-[var(--text)]">
                Password
              </label>
              <input
                id="password"
                type="password"
                required
                minLength={mode === "signup" ? 8 : 1}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={mode === "signup" ? "Min 8 characters" : "Your password"}
                className="mt-1 w-full rounded-[12px] border border-[var(--border)] bg-[var(--surface)] px-3.5 py-2.5 text-sm text-[var(--text)] focus:border-[var(--primary)] focus:outline-none"
              />
            </div>

            {mode === "signup" && (
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="city" className="block text-xs font-medium text-[var(--text)]">
                    City
                  </label>
                  <select
                    id="city"
                    value={city}
                    onChange={(e) => setCity(e.target.value as City)}
                    className="mt-1 w-full rounded-[12px] border border-[var(--border)] bg-[var(--surface)] px-3 py-2.5 text-sm text-[var(--text)] focus:border-[var(--primary)] focus:outline-none"
                  >
                    {CITIES.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="diet" className="block text-xs font-medium text-[var(--text)]">
                    Diet
                  </label>
                  <select
                    id="diet"
                    value={diet}
                    onChange={(e) => setDiet(e.target.value as Diet)}
                    className="mt-1 w-full rounded-[12px] border border-[var(--border)] bg-[var(--surface)] px-3 py-2.5 text-sm text-[var(--text)] focus:border-[var(--primary)] focus:outline-none"
                  >
                    {DIETS.map((d) => (
                      <option key={d} value={d}>
                        {d}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            )}

            {error && (
              <div
                role="alert"
                className="rounded-[10px] border border-[#ffc9c9] bg-[#fff5f5] px-3 py-2 text-xs text-[var(--danger)]"
              >
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-[12px] bg-[var(--primary)] px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-[var(--primary-hover)] disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--primary)]"
            >
              {loading
                ? "Please wait…"
                : mode === "signup"
                  ? "Create account & set preferences"
                  : "Log in to Genie"}
            </button>
          </form>
        </div>
      </section>

      {/* Right 3D editorial showcase */}
      <section className="hidden flex-col items-center justify-center border-l border-[var(--border)] bg-gradient-to-br from-[#fff4e6] via-[#fffbf5] to-[#ffe8cc]/50 p-12 lg:flex">
        <GenieOrb3D size="hero" state={loading ? "thinking" : "idle"} />
        <h2 className="mt-12 max-w-sm text-center text-2xl font-bold tracking-tight text-[var(--text)]">
          Order from any AI assistant, safely every time.
        </h2>
        <p className="mt-3 max-w-sm text-center text-sm text-[var(--muted)]">
          Allergens, diets, spending caps, and confirmation tokens are enforced in Postgres &
          backend services — never left to chance in a prompt.
        </p>
      </section>
    </main>
  );
}
