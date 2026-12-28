"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { FoodHero3D } from "@/components/FoodHero3D";
import { GenieOrb3D } from "@/components/GenieOrb3D";
import { GoogleSignInButton } from "@/components/GoogleSignInButton";
import { ApiError, login, setStoredToken, signup } from "@/lib/api";
import type { City, Diet } from "@/lib/types";

const CITIES: City[] = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];
const DIETS: Diet[] = ["veg", "jain", "eggetarian", "nonveg"];

function LoginFormInner() {
  const router = useRouter();
  const params = useSearchParams();
  const [mode, setMode] = useState<"login" | "signup">("signup");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [city, setCity] = useState<City>("Bengaluru");
  const [diet, setDiet] = useState<Diet>("veg");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const qMode = params.get("mode");
    if (qMode === "login") setMode("login");
    const qCity = params.get("city");
    if (qCity && CITIES.includes(qCity as City)) {
      setCity(qCity as City);
      setMode("signup");
    }
  }, [params]);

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
      <section className="flex flex-col justify-center px-6 py-10 sm:px-12 lg:px-16">
        <div className="mx-auto w-full max-w-md">
          <Link
            href="/"
            className="mb-6 inline-flex items-center gap-1.5 text-xs font-medium text-[var(--muted)] hover:text-[var(--text)]"
          >
            ← Back to home
          </Link>

          <div className="flex items-center gap-3">
            <GenieOrb3D size="mini" state={loading ? "thinking" : "idle"} />
            <div>
              <h1 className="font-display text-2xl font-extrabold tracking-tight text-[var(--text)]">
                Twiggy <span className="text-[var(--primary)]">Genie</span>
              </h1>
              <p className="text-xs text-[var(--muted)]">
                Safe food ordering over remote MCP
              </p>
            </div>
          </div>

          <div className="mt-8 inline-flex rounded-full border border-[var(--border)] bg-[var(--surface)] p-1 shadow-xs">
            <button
              type="button"
              onClick={() => {
                setMode("signup");
                setError(null);
              }}
              className={`rounded-full px-5 py-1.5 text-xs font-semibold transition ${
                mode === "signup"
                  ? "bg-[var(--espresso)] text-white"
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
              className={`rounded-full px-5 py-1.5 text-xs font-semibold transition ${
                mode === "login"
                  ? "bg-[var(--espresso)] text-white"
                  : "text-[var(--muted)] hover:text-[var(--text)]"
              }`}
            >
              Log in
            </button>
          </div>

          <div className="mt-6">
            <GoogleSignInButton
              mode={mode}
              city={city}
              diet={diet}
              disabled={loading}
              onBusyChange={setLoading}
              onError={(msg) => setError(msg)}
              onSuccess={(res) => {
                setError(null);
                setStoredToken(res.token);
                router.push(res.is_new_user ? "/onboarding" : "/");
              }}
            />
          </div>

          <div className="my-5 flex items-center gap-3">
            <span className="h-px flex-1 bg-[var(--border)]" />
            <span className="text-[11px] font-medium uppercase tracking-wider text-[var(--muted)]">
              or continue with email
            </span>
            <span className="h-px flex-1 bg-[var(--border)]" />
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="email" className="block text-xs font-semibold text-[var(--text)]">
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
              <label htmlFor="password" className="block text-xs font-semibold text-[var(--text)]">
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
                  <label htmlFor="city" className="block text-xs font-semibold text-[var(--text)]">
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
                  <label htmlFor="diet" className="block text-xs font-semibold text-[var(--text)]">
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
              className="w-full rounded-full bg-[var(--primary)] px-5 py-3 text-sm font-bold text-white shadow-sm transition hover:bg-[var(--primary-hover)] disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--primary)]"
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

      {/* Right bold saffron 3D food hero panel */}
      <section className="hero-saffron-bg hidden flex-col items-center justify-center p-12 text-white lg:flex">
        <FoodHero3D />
        <h2 className="font-display mt-8 max-w-sm text-center text-2xl font-extrabold tracking-tight">
          Order from any AI assistant, safely every time.
        </h2>
        <p className="mt-2.5 max-w-sm text-center text-sm text-white/85">
          Allergens, diets, spending caps, and confirmation tokens live in Postgres and backend
          services, never left to chance in a prompt.
        </p>
      </section>
    </main>
  );
}

export default function LoginPage() {
  return (
    <Suspense
      fallback={
        <main className="flex min-h-screen items-center justify-center bg-[var(--bg)] text-sm text-[var(--muted)]">
          Loading…
        </main>
      }
    >
      <LoginFormInner />
    </Suspense>
  );
}
