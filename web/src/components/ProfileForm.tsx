"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { GenieOrb3D } from "@/components/GenieOrb3D";
import {
  API_BASE_URL,
  ApiError,
  createMcpToken,
  getProfile,
  getStoredToken,
  listMcpTokens,
  revokeMcpToken,
  updateProfile,
} from "@/lib/api";
import type { Allergen, City, Diet, McpTokenSummary } from "@/lib/types";

const CITIES: City[] = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];
const DIETS: Array<{ value: Diet; label: string; desc: string }> = [
  { value: "veg", label: "Vegetarian", desc: "Veg dishes only (no egg/meat)" },
  { value: "jain", label: "Jain", desc: "Strict veg & jain-friendly only" },
  { value: "eggetarian", label: "Eggetarian", desc: "Veg and egg dishes" },
  { value: "nonveg", label: "Non-veg", desc: "All dishes (allergens still blocked)" },
];
const ALLERGENS: Allergen[] = [
  "peanut",
  "tree_nut",
  "dairy",
  "gluten",
  "soy",
  "egg",
  "shellfish",
];

export function ProfileForm({ onboarding = false }: { onboarding?: boolean }) {
  const router = useRouter();
  const [city, setCity] = useState<City>("Bengaluru");
  const [address, setAddress] = useState("");
  const [diet, setDiet] = useState<Diet>("veg");
  const [allergens, setAllergens] = useState<Allergen[]>([]);
  const [budget, setBudget] = useState(500);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [tokens, setTokens] = useState<McpTokenSummary[]>([]);
  const [newToken, setNewToken] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!getStoredToken()) {
      router.replace("/login");
      return;
    }
    (async () => {
      try {
        const p = await getProfile();
        setCity(p.city);
        setAddress(p.address ?? "");
        setDiet(p.diet);
        setAllergens(p.allergens);
        setBudget(p.budget);
        if (!onboarding) {
          setTokens(await listMcpTokens());
        }
      } catch (err) {
        if (err instanceof ApiError && err.status === 401) {
          router.replace("/login");
          return;
        }
        setError("Could not load profile");
      } finally {
        setLoading(false);
      }
    })();
  }, [onboarding, router]);

  function toggleAllergen(a: Allergen) {
    setAllergens((prev) =>
      prev.includes(a) ? prev.filter((item) => item !== a) : [...prev, a]
    );
  }

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      await updateProfile({
        city,
        address: address.trim() || null,
        diet,
        allergens,
        budget: Number(budget) || 500,
      });
      if (onboarding) {
        router.push("/");
      } else {
        setNotice("Profile saved.");
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save profile");
    } finally {
      setSaving(false);
    }
  }

  async function handleCreateToken() {
    setError(null);
    setCopied(false);
    try {
      const created = await createMcpToken();
      setNewToken(created.token);
      setTokens(await listMcpTokens());
    } catch {
      setError("Could not create MCP token");
    }
  }

  async function handleRevoke(prefix: string) {
    try {
      await revokeMcpToken(prefix);
      setTokens(await listMcpTokens());
    } catch {
      setError("Could not revoke token");
    }
  }

  async function copyText(value: string) {
    await navigator.clipboard.writeText(value);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  if (loading) {
    return (
      <main className="mx-auto flex min-h-screen max-w-2xl items-center justify-center p-6 text-sm text-[var(--muted)]">
        Loading preferences…
      </main>
    );
  }

  const mcpConfigSnippet = JSON.stringify(
    {
      mcpServers: {
        "twiggy-genie": {
          command: "npx",
          args: [
            "-y",
            "mcp-remote",
            `${API_BASE_URL}/mcp`,
            "--header",
            `Authorization: Bearer ${newToken ?? "YOUR_TOKEN"}`,
          ],
        },
      },
    },
    null,
    2
  );

  return (
    <main className="mx-auto min-h-screen max-w-2xl px-4 py-8 sm:px-6">
      <div className="mb-6 flex items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <GenieOrb3D size="mini" />
          <div>
            <h1 className="text-xl font-bold text-[var(--text)]">
              {onboarding ? "Set up your dining safety profile" : "Profile & MCP Access"}
            </h1>
            <p className="text-xs text-[var(--muted)]">
              Enforced automatically across Genie chat and every external MCP client.
            </p>
          </div>
        </div>
        {!onboarding && (
          <Link
            href="/"
            className="rounded-[10px] border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-xs font-medium text-[var(--text)] hover:bg-[var(--surface-warm)]"
          >
            ← Back to chat
          </Link>
        )}
      </div>

      <form
        onSubmit={handleSave}
        className="space-y-6 rounded-[16px] border border-[var(--border)] bg-[var(--surface)] p-6 shadow-sm"
      >
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="city" className="block text-xs font-semibold text-[var(--text)]">
              City
            </label>
            <select
              id="city"
              value={city}
              onChange={(e) => setCity(e.target.value as City)}
              className="mt-1 w-full rounded-[10px] border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
            >
              {CITIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="budget" className="block text-xs font-semibold text-[var(--text)]">
              Default budget (₹)
            </label>
            <input
              id="budget"
              type="number"
              min={1}
              value={budget}
              onChange={(e) => setBudget(Number(e.target.value))}
              className="font-mono-code mt-1 w-full rounded-[10px] border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
            />
          </div>
        </div>

        <div>
          <label htmlFor="address" className="block text-xs font-semibold text-[var(--text)]">
            Delivery address (optional)
          </label>
          <input
            id="address"
            type="text"
            value={address}
            onChange={(e) => setAddress(e.target.value)}
            placeholder={`Defaults to ${city} Center`}
            className="mt-1 w-full rounded-[10px] border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
          />
        </div>

        <fieldset>
          <legend className="text-xs font-semibold text-[var(--text)]">Diet</legend>
          <div className="mt-2 grid gap-2 sm:grid-cols-2">
            {DIETS.map((d) => (
              <label
                key={d.value}
                className={`flex cursor-pointer items-start gap-2.5 rounded-[12px] border p-3 text-xs transition ${
                  diet === d.value
                    ? "border-[var(--primary)] bg-[#fff4e6]"
                    : "border-[var(--border)] bg-[var(--bg)] hover:bg-[var(--surface-warm)]"
                }`}
              >
                <input
                  type="radio"
                  name="diet"
                  value={d.value}
                  checked={diet === d.value}
                  onChange={() => setDiet(d.value)}
                  className="mt-0.5 accent-[var(--primary)]"
                />
                <span>
                  <span className="block font-semibold text-[var(--text)]">{d.label}</span>
                  <span className="text-[var(--muted)]">{d.desc}</span>
                </span>
              </label>
            ))}
          </div>
        </fieldset>

        <div>
          <div className="text-xs font-semibold text-[var(--text)]">Allergens to strictly block</div>
          <div className="mt-2 flex flex-wrap gap-2">
            {ALLERGENS.map((a) => {
              const active = allergens.includes(a);
              return (
                <button
                  key={a}
                  type="button"
                  aria-pressed={active}
                  onClick={() => toggleAllergen(a)}
                  className={`rounded-full border px-3 py-1.5 text-xs font-medium transition focus-visible:outline-2 focus-visible:outline-[var(--primary)] ${
                    active
                      ? "border-[var(--danger)] bg-[#fff5f5] text-[var(--danger)]"
                      : "border-[var(--border)] bg-[var(--bg)] text-[var(--muted)] hover:text-[var(--text)]"
                  }`}
                >
                  {active ? "✕ No " : "+ "}
                  {a.replace("_", " ")}
                </button>
              );
            })}
          </div>
        </div>

        {error && (
          <div role="alert" className="rounded-[10px] border border-[#ffc9c9] bg-[#fff5f5] px-3 py-2 text-xs text-[var(--danger)]">
            {error}
          </div>
        )}
        {notice && (
          <div className="rounded-[10px] border border-[#b2f2bb] bg-[#ebfbee] px-3 py-2 text-xs text-[var(--success)]">
            ✓ {notice}
          </div>
        )}

        <button
          type="submit"
          disabled={saving}
          className="w-full rounded-[12px] bg-[var(--primary)] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[var(--primary-hover)] disabled:opacity-60"
        >
          {saving ? "Saving…" : onboarding ? "Save & start ordering →" : "Save profile"}
        </button>
      </form>

      {!onboarding && (
        <section className="mt-6 space-y-4 rounded-[16px] border border-[var(--border)] bg-[var(--surface)] p-6 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-bold text-[var(--text)]">External MCP Tokens</h2>
              <p className="text-xs text-[var(--muted)]">
                Connect Cursor, Claude Desktop, or MCP Inspector to <code className="font-mono-code">/mcp</code>.
              </p>
            </div>
            <button
              type="button"
              onClick={handleCreateToken}
              className="rounded-[10px] bg-[var(--primary)] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[var(--primary-hover)]"
            >
              + Create MCP token
            </button>
          </div>

          {newToken && (
            <div className="rounded-[12px] border border-[#ffd43b] bg-[#fff9db] p-3 text-xs">
              <div className="font-semibold text-[#8a4b00]">
                Copy now — shown once (stored only as SHA-256 hash):
              </div>
              <div className="mt-2 flex items-center gap-2">
                <code className="font-mono-code flex-1 truncate rounded-lg border border-[var(--border)] bg-white px-2.5 py-1.5 text-[11px]">
                  {newToken}
                </code>
                <button
                  type="button"
                  onClick={() => copyText(newToken)}
                  className="shrink-0 rounded-lg bg-[var(--text)] px-3 py-1.5 text-[11px] font-semibold text-white"
                >
                  {copied ? "Copied!" : "Copy"}
                </button>
              </div>
              <pre className="font-mono-code mt-3 overflow-auto rounded-lg border border-[var(--border)] bg-white p-2.5 text-[10px]">
                {mcpConfigSnippet}
              </pre>
            </div>
          )}

          {tokens.length > 0 && (
            <ul className="divide-y divide-[var(--border)] rounded-[12px] border border-[var(--border)] bg-[var(--bg)] text-xs">
              {tokens.map((t) => (
                <li key={`${t.prefix}-${t.created_at}`} className="flex items-center justify-between gap-2 px-3 py-2.5">
                  <span className="font-mono-code">
                    {t.prefix}…{" "}
                    <span className="ml-2 text-[10px] text-[var(--muted)]">
                      {t.revoked_at ? "revoked" : `expires ${new Date(t.expires_at).toLocaleDateString()}`}
                    </span>
                  </span>
                  {!t.revoked_at && (
                    <button
                      type="button"
                      onClick={() => handleRevoke(t.prefix)}
                      className="text-[11px] font-medium text-[var(--danger)] hover:underline"
                    >
                      Revoke
                    </button>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </main>
  );
}
