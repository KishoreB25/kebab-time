"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { BlockedNotice } from "@/components/BlockedNotice";
import { CartPanel } from "@/components/CartPanel";
import { ConfirmationCard } from "@/components/ConfirmationCard";
import { GenieOrb3D, type OrbState } from "@/components/GenieOrb3D";
import { LandingHome } from "@/components/LandingHome";
import { ToolTrace } from "@/components/ToolTrace";
import { VoiceButton } from "@/components/VoiceButton";
import {
  ApiError,
  confirmOrderClick,
  getCart,
  getChatSession,
  getOrders,
  getProfile,
  getStoredSessionId,
  getStoredToken,
  getSuggestions,
  setStoredSessionId,
  setStoredToken,
  streamChat,
  type SuggestionPayload,
} from "@/lib/api";
import type {
  CartView,
  ChatTurnItem,
  ConfirmationData,
  OrderView,
  Profile,
} from "@/lib/types";

const SUGGESTION_CHIPS = [
  "Something spicy under 300",
  "Jain lunch",
  "Dessert under 150",
];

function uid(): string {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

export default function ChatPage() {
  const router = useRouter();
  const [authReady, setAuthReady] = useState(false);
  const [signedIn, setSignedIn] = useState(false);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [cart, setCart] = useState<CartView | null>(null);
  const [latestOrder, setLatestOrder] = useState<OrderView | null>(null);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatTurnItem[]>([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [confirmingId, setConfirmingId] = useState<string | null>(null);
  const [orbState, setOrbState] = useState<OrbState>("idle");
  const [bootError, setBootError] = useState<string | null>(null);
  const [lastFailedText, setLastFailedText] = useState<string | null>(null);
  const [suggestions, setSuggestions] = useState<SuggestionPayload | null>(null);
  const [ttsEnabled, setTtsEnabled] = useState(false);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  const refreshOrder = useCallback(async () => {
    try {
      const list = await getOrders();
      setLatestOrder(list[0] ?? null);
    } catch {
      // non-fatal during polling
    }
  }, []);

  useEffect(() => {
    if (!getStoredToken()) {
      setSignedIn(false);
      setAuthReady(true);
      return;
    }
    setSignedIn(true);
    setAuthReady(true);
    const storedSid = getStoredSessionId();
    if (storedSid) setSessionId(storedSid);

    (async () => {
      try {
        const [p, c, orders] = await Promise.all([
          getProfile(),
          getCart(),
          getOrders(),
        ]);
        setProfile(p);
        setCart(c);
        setLatestOrder(orders[0] ?? null);
        getSuggestions().then(setSuggestions).catch(() => {});

        if (storedSid) {
          const hist = await getChatSession(storedSid);
          const restored: ChatTurnItem[] = hist
            .filter((h) => h.role === "user" || h.role === "assistant")
            .map((h) => ({
              id: `hist-${h.id}`,
              role: h.role as "user" | "assistant",
              text: h.content?.text ?? "",
            }))
            .filter((m) => m.text.length > 0);
          setMessages(restored);
        }

        const pendingPrompt = window.sessionStorage.getItem("twiggy_pending_prompt");
        if (pendingPrompt) {
          window.sessionStorage.removeItem("twiggy_pending_prompt");
          setInput(pendingPrompt);
        }
      } catch (err) {
        if (err instanceof ApiError && err.status === 401) {
          setStoredToken(null);
          setSignedIn(false);
          return;
        }
        setBootError("Could not reach the Twiggy Genie API. Is the backend running?");
      }
    })();
  }, []);

  // Poll order status every 5 s while active
  useEffect(() => {
    if (!latestOrder) return;
    if (latestOrder.status === "DELIVERED" || latestOrder.status === "CANCELLED") return;
    const id = window.setInterval(refreshOrder, 5000);
    return () => window.clearInterval(id);
  }, [latestOrder, refreshOrder]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streaming]);

  async function sendMessage(rawText: string) {
    const text = rawText.trim();
    if (!text || streaming) return;

    setInput("");
    setLastFailedText(null);
    setStreaming(true);
    setOrbState("thinking");

    const assistantId = uid();
    setMessages((prev) => [
      ...prev,
      { id: uid(), role: "user", text },
      { id: assistantId, role: "assistant", text: "", traces: [] },
    ]);

    const patchAssistant = (fn: (m: ChatTurnItem) => ChatTurnItem) => {
      setMessages((prev) => prev.map((m) => (m.id === assistantId ? fn(m) : m)));
    };

    try {
      await streamChat(text, sessionId, (evt) => {
        if (evt.event === "token") {
          const chunk = String(evt.data.text ?? "");
          patchAssistant((m) => ({ ...m, text: m.text + chunk }));
        } else if (evt.event === "tool_call") {
          const name = String(evt.data.name ?? "tool");
          const args = (evt.data.arguments ?? {}) as Record<string, unknown>;
          patchAssistant((m) => ({
            ...m,
            traces: [
              ...(m.traces ?? []),
              { id: uid(), name, arguments: args, pending: true },
            ],
          }));
        } else if (evt.event === "tool_result") {
          const name = String(evt.data.name ?? "tool");
          const duration = Number(evt.data.duration_ms ?? 0);
          const result = (evt.data.result ?? {}) as Record<string, unknown>;
          const ok = Boolean(result.ok);
          const errCode = (result.error_code ?? null) as string | null;
          if (!ok) {
            setOrbState("blocked");
          }
          patchAssistant((m) => {
            const traces = [...(m.traces ?? [])];
            const idx = traces.findIndex((t) => t.pending && t.name === name);
            if (idx >= 0) {
              traces[idx] = {
                ...traces[idx],
                pending: false,
                duration_ms: duration,
                result,
                ok,
                error_code: errCode,
              };
            } else {
              traces.push({
                id: uid(),
                name,
                duration_ms: duration,
                result,
                ok,
                error_code: errCode,
              });
            }
            const blocked =
              !ok && errCode
                ? { code: errCode, message: String(result.message ?? "Blocked by guardrail") }
                : m.blocked;
            return { ...m, traces, blocked };
          });
        } else if (evt.event === "cart") {
          setCart(evt.data as unknown as CartView);
        } else if (evt.event === "confirmation") {
          patchAssistant((m) => ({
            ...m,
            confirmation: evt.data as unknown as ConfirmationData,
          }));
        } else if (evt.event === "order") {
          setOrbState("confirmed");
          void refreshOrder();
        } else if (evt.event === "error") {
          const msg = String(evt.data.message ?? "Something went wrong");
          setOrbState("blocked");
          setLastFailedText(text);
          patchAssistant((m) => ({ ...m, error: msg }));
        } else if (evt.event === "done") {
          const sid = evt.data.session_id ? String(evt.data.session_id) : null;
          if (sid) {
            setSessionId(sid);
            setStoredSessionId(sid);
          }
          patchAssistant((m) => ({
            ...m,
            meta: {
              model: evt.data.model ? String(evt.data.model) : undefined,
              provider_used: evt.data.provider_used ? String(evt.data.provider_used) : undefined,
              tool_calls:
                typeof evt.data.tool_calls === "number" ? evt.data.tool_calls : undefined,
              latency_ms:
                typeof evt.data.latency_ms === "number" ? evt.data.latency_ms : undefined,
            },
          }));
        }
      });
    } catch (err) {
      setOrbState("blocked");
      setLastFailedText(text);
      patchAssistant((m) => ({
        ...m,
        error: err instanceof Error ? err.message : "Network error while streaming",
      }));
    } finally {
      setStreaming(false);
      setOrbState((curr) => (curr === "thinking" ? "idle" : curr));
    }
  }

  // Bonus 11C: Optional TTS readout when assistant finishes a turn
  const prevStreaming = useRef(false);
  useEffect(() => {
    if (prevStreaming.current && !streaming && ttsEnabled && typeof window !== "undefined" && "speechSynthesis" in window) {
      const last = [...messages].reverse().find((m) => m.role === "assistant" && m.text);
      if (last) {
        window.speechSynthesis.cancel();
        const utter = new SpeechSynthesisUtterance(last.text.slice(0, 320));
        utter.lang = "en-IN";
        window.speechSynthesis.speak(utter);
      }
    }
    prevStreaming.current = streaming;
  }, [streaming, ttsEnabled, messages]);

  async function handleConfirm(confirmationId: string) {
    setConfirmingId(confirmationId);
    setOrbState("thinking");
    try {
      const res = await confirmOrderClick(confirmationId, sessionId);
      if (res.cart) setCart(res.cart);

      if (res.ok && res.order) {
        const status = String(res.order.status ?? "");
        if (status === "NEEDS_SECOND_CONFIRMATION") {
          setOrbState("idle");
          setMessages((prev) => [
            ...prev,
            {
              id: uid(),
              role: "assistant",
              text: "This is a large order (above ₹2,000). Please confirm once more to place it.",
              confirmation: {
                confirmation_id: String(res.order?.confirmation_id ?? ""),
                level: 2,
                total: Number(res.order?.total ?? 0),
                eta_minutes: Number(res.order?.eta_minutes ?? 0),
                warnings: ["LARGE_ORDER"],
                expires_at: String(res.order?.expires_at ?? new Date(Date.now() + 300_000).toISOString()),
              },
            },
          ]);
        } else {
          setOrbState("confirmed");
          await refreshOrder();
          setMessages((prev) => [
            ...prev,
            {
              id: uid(),
              role: "assistant",
              text: `✓ Order placed! ID: ${String(res.order?.order_id ?? "")} · Total ₹${Number(
                res.order?.total ?? 0
              )} · ETA ~${Number(res.order?.eta_minutes ?? 0)} min.`,
            },
          ]);
        }
      } else {
        setOrbState("blocked");
        setMessages((prev) => [
          ...prev,
          {
            id: uid(),
            role: "assistant",
            text: "",
            blocked: {
              code: String(res.error_code ?? "CONFIRMATION_INVALID"),
              message: res.message || "Could not place order. Please preview again.",
            },
          },
        ]);
      }
    } catch (err) {
      setOrbState("blocked");
      setMessages((prev) => [
        ...prev,
        {
          id: uid(),
          role: "assistant",
          text: "",
          error: err instanceof Error ? err.message : "Confirmation request failed",
        },
      ]);
    } finally {
      setConfirmingId(null);
    }
  }

  function handleSignOut() {
    setStoredToken(null);
    setStoredSessionId(null);
    setSignedIn(false);
    setMessages([]);
    setCart(null);
    setProfile(null);
    router.replace("/");
  }

  if (!authReady) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[var(--bg)] text-sm text-[var(--muted)]">
        Loading Twiggy Genie…
      </div>
    );
  }

  if (!signedIn) {
    return <LandingHome />;
  }

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-[var(--bg)]">
      {/* Header */}
      <header className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-b border-[var(--border)] bg-[var(--surface)] px-4 py-2.5">
        <div className="flex min-w-0 items-center gap-2.5">
          <GenieOrb3D size="mini" state={orbState} />
          <div className="min-w-0">
            <h1 className="truncate text-sm font-bold text-[var(--text)]">Twiggy Genie</h1>
            <div className="flex flex-wrap items-center gap-1.5 text-[10px]">
              {profile && (
                <>
                  <span className="rounded-full bg-[var(--surface-warm)] px-2 py-0.5 font-semibold text-[var(--text)]">
                    {profile.diet}
                  </span>
                  <span className="rounded-full bg-[var(--surface-warm)] px-2 py-0.5 text-[var(--muted)]">
                    {profile.city}
                  </span>
                  <span className="font-mono-code rounded-full bg-[var(--surface-warm)] px-2 py-0.5 text-[var(--muted)]">
                    ₹{profile.budget}
                  </span>
                  {profile.allergens.map((a) => (
                    <span
                      key={a}
                      className="rounded-full border border-[#ffc9c9] bg-[#fff5f5] px-2 py-0.5 font-medium text-[var(--danger)]"
                    >
                      No {a}
                    </span>
                  ))}
                </>
              )}
            </div>
          </div>
        </div>

        <nav className="flex shrink-0 items-center gap-2">
          <button
            type="button"
            onClick={() => setTtsEnabled((v) => !v)}
            aria-pressed={ttsEnabled}
            title="Read Genie replies aloud (Web Speech)"
            className={`rounded-[8px] border px-2 py-1.5 text-xs font-medium ${
              ttsEnabled
                ? "border-[var(--primary)] bg-[#fff4e6] text-[var(--primary)]"
                : "border-[var(--border)] bg-[var(--bg)] text-[var(--muted)]"
            }`}
          >
            {ttsEnabled ? "🔊 Voice on" : "🔇 Voice"}
          </button>
          <Link
            href="/profile"
            className="rounded-[8px] border border-[var(--border)] bg-[var(--bg)] px-2.5 py-1.5 text-xs font-medium text-[var(--text)] hover:bg-[var(--surface-warm)]"
          >
            Profile & MCP
          </Link>
          <button
            type="button"
            onClick={handleSignOut}
            className="rounded-[8px] px-2.5 py-1.5 text-xs font-medium text-[var(--muted)] hover:bg-[var(--surface-warm)] hover:text-[var(--text)]"
          >
            Sign out
          </button>
        </nav>
      </header>

      {/* Main split */}
      <div className="flex min-h-0 flex-1 overflow-hidden">
        <main className="flex min-w-0 flex-1 flex-col">
          <div className="flex-1 overflow-y-auto px-4 py-5 pb-24 md:pb-6">
            <div className="mx-auto max-w-2xl space-y-4">
              {bootError && (
                <div
                  role="alert"
                  className="rounded-[12px] border border-[#ffc9c9] bg-[#fff5f5] p-3 text-xs text-[var(--danger)]"
                >
                  {bootError}
                </div>
              )}

              {messages.length === 0 && !bootError && (
                <div className="flex flex-col items-center py-8 text-center">
                  <GenieOrb3D size="welcome" state={orbState} />
                  <h2 className="mt-6 text-lg font-bold text-[var(--text)]">
                    What are you craving today?
                  </h2>
                  <p className="mt-1 max-w-sm text-xs text-[var(--muted)]">
                    {suggestions
                      ? `${suggestions.headline}${
                          suggestions.weather?.temp_c !== null && suggestions.weather?.temp_c !== undefined
                            ? ` · ${Math.round(suggestions.weather.temp_c)}°C (${suggestions.weather.condition})`
                            : ""
                        } · IST`
                      : "Try English, Hinglish, or voice. Every dish is checked against your diet, allergies, and caps."}
                  </p>
                  <div className="mt-5 flex flex-wrap justify-center gap-2">
                    {(suggestions?.chips?.length ? suggestions.chips : SUGGESTION_CHIPS).map((chip) => (
                      <button
                        key={chip}
                        type="button"
                        onClick={() => sendMessage(chip)}
                        className="rounded-full border border-[var(--border)] bg-[var(--surface)] px-3.5 py-2 text-xs font-medium text-[var(--text)] shadow-xs transition hover:-translate-y-0.5 hover:border-[var(--primary)] hover:text-[var(--primary)]"
                      >
                        {chip}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {messages.map((msg) => (
                <div
                  key={msg.id}
                  className={msg.role === "user" ? "flex justify-end" : "space-y-2"}
                >
                  {msg.role === "user" ? (
                    <div className="max-w-[85%] rounded-[16px] rounded-br-sm bg-[var(--primary)] px-4 py-2.5 text-sm text-white shadow-xs">
                      {msg.text}
                    </div>
                  ) : (
                    <>
                      {msg.traces && msg.traces.length > 0 && (
                        <div className="space-y-1.5">
                          {msg.traces.map((t) => (
                            <ToolTrace key={t.id} entry={t} />
                          ))}
                        </div>
                      )}

                      {msg.blocked && (
                        <BlockedNotice
                          code={msg.blocked.code}
                          message={msg.blocked.message}
                          onSuggestAlternative={(p) => void sendMessage(p)}
                        />
                      )}

                      {msg.text && (
                        <div className="rounded-[16px] rounded-bl-sm border border-[var(--border)] bg-[var(--surface)] px-4 py-3 text-sm leading-relaxed text-[var(--text)] shadow-xs whitespace-pre-wrap">
                          {msg.text}
                        </div>
                      )}

                      {msg.confirmation && (
                        <ConfirmationCard
                          data={msg.confirmation}
                          confirming={confirmingId === msg.confirmation.confirmation_id}
                          onConfirm={(cid) => void handleConfirm(cid)}
                          onChange={() => setInput("Change my order: ")}
                          onPreviewAgain={() => void sendMessage("Preview my order again")}
                        />
                      )}

                      {msg.error && (
                        <div
                          role="alert"
                          className="flex flex-wrap items-center justify-between gap-2 rounded-[12px] border border-[#ffc9c9] bg-[#fff5f5] px-3 py-2 text-xs text-[var(--danger)]"
                        >
                          <span>{msg.error}</span>
                          {lastFailedText && (
                            <button
                              type="button"
                              onClick={() => void sendMessage(lastFailedText)}
                              className="rounded-lg border border-[#ffa8a8] bg-white px-2.5 py-1 text-[11px] font-semibold"
                            >
                              Retry
                            </button>
                          )}
                        </div>
                      )}

                      {msg.meta && msg.meta.model && (
                        <div className="font-mono-code text-[10px] text-[var(--muted)]">
                          {msg.meta.model} · {msg.meta.tool_calls ?? 0} tool(s) ·{" "}
                          {msg.meta.latency_ms ?? 0}ms
                        </div>
                      )}
                    </>
                  )}
                </div>
              ))}

              {streaming && (
                <div className="inline-flex items-center gap-1 rounded-full border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-xs text-[var(--muted)]">
                  <span className="genie-dot h-1.5 w-1.5 rounded-full bg-[var(--primary)]" />
                  <span
                    className="genie-dot h-1.5 w-1.5 rounded-full bg-[var(--primary)]"
                    style={{ animationDelay: "150ms" }}
                  />
                  <span
                    className="genie-dot h-1.5 w-1.5 rounded-full bg-[var(--primary)]"
                    style={{ animationDelay: "300ms" }}
                  />
                  <span className="ml-1">Working…</span>
                </div>
              )}

              <div ref={bottomRef} />
            </div>
          </div>

          {/* Input composer */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void sendMessage(input);
            }}
            className="hidden shrink-0 border-t border-[var(--border)] bg-[var(--surface)] px-4 py-3 md:block"
          >
            <div className="mx-auto flex max-w-2xl items-center gap-2">
              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Ask Genie: 'something spicy under 300, no peanuts' or 'make it two'"
                className="flex-1 rounded-[12px] border border-[var(--border)] bg-[var(--bg)] px-4 py-2.5 text-sm text-[var(--text)] focus:border-[var(--primary)] focus:outline-none"
              />
              <VoiceButton
                disabled={streaming}
                onTranscript={(t) => setInput((prev) => (prev ? `${prev} ${t}` : t))}
              />
              <button
                type="submit"
                disabled={streaming || !input.trim()}
                className="rounded-[12px] bg-[var(--primary)] px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-[var(--primary-hover)] disabled:opacity-50"
              >
                Send
              </button>
            </div>
          </form>

          {/* Mobile composer positioned above bottom Cart bar */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void sendMessage(input);
            }}
            className="fixed inset-x-0 bottom-[58px] z-20 border-t border-[var(--border)] bg-[var(--surface)] px-3 py-2 md:hidden"
          >
            <div className="flex items-center gap-2">
              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Message Genie…"
                className="min-w-0 flex-1 rounded-[10px] border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm focus:border-[var(--primary)] focus:outline-none"
              />
              <button
                type="submit"
                disabled={streaming || !input.trim()}
                className="shrink-0 rounded-[10px] bg-[var(--primary)] px-3.5 py-2 text-xs font-semibold text-white disabled:opacity-50"
              >
                Send
              </button>
            </div>
          </form>
        </main>

        <CartPanel cart={cart} latestOrder={latestOrder} />
      </div>
    </div>
  );
}
