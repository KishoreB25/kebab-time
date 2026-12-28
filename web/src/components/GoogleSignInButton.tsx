"use client";

import { useEffect, useRef, useState } from "react";
import { ApiError, googleLogin } from "@/lib/api";
import type { AuthResponse, City, Diet } from "@/lib/types";

declare global {
  interface Window {
    google?: {
      accounts: {
        id: {
          initialize: (options: {
            client_id: string;
            callback: (response: { credential?: string }) => void;
            auto_select?: boolean;
          }) => void;
          renderButton: (
            parent: HTMLElement,
            options: {
              type?: "standard" | "icon";
              theme?: "outline" | "filled_blue" | "filled_black";
              size?: "large" | "medium" | "small";
              text?: "signin_with" | "signup_with" | "continue_with";
              shape?: "rectangular" | "pill" | "circle" | "square";
              width?: number;
            }
          ) => void;
        };
      };
    };
  }
}

const GOOGLE_CLIENT_ID = (process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID ?? "").trim();
const GIS_SCRIPT_ID = "google-identity-services";

function loadGisScript(): Promise<void> {
  if (typeof window === "undefined") return Promise.resolve();
  if (window.google?.accounts?.id) return Promise.resolve();

  return new Promise((resolve, reject) => {
    const existing = document.getElementById(GIS_SCRIPT_ID) as HTMLScriptElement | null;
    if (existing) {
      existing.addEventListener("load", () => resolve(), { once: true });
      existing.addEventListener("error", () => reject(new Error("Google script failed")), {
        once: true,
      });
      return;
    }

    const script = document.createElement("script");
    script.id = GIS_SCRIPT_ID;
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.defer = true;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error("Google script failed"));
    document.head.appendChild(script);
  });
}

interface GoogleSignInButtonProps {
  mode: "login" | "signup";
  city: City;
  diet: Diet;
  disabled?: boolean;
  onSuccess: (res: AuthResponse) => void;
  onError: (message: string) => void;
  onBusyChange?: (busy: boolean) => void;
}

export function GoogleSignInButton({
  mode,
  city,
  diet,
  disabled,
  onSuccess,
  onError,
  onBusyChange,
}: GoogleSignInButtonProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [scriptReady, setScriptReady] = useState(false);
  const [scriptError, setScriptError] = useState(false);

  const latestRef = useRef({ city, diet, onSuccess, onError, onBusyChange });
  latestRef.current = { city, diet, onSuccess, onError, onBusyChange };

  useEffect(() => {
    if (!GOOGLE_CLIENT_ID || GOOGLE_CLIENT_ID.startsWith("replace-")) return;
    let cancelled = false;

    loadGisScript()
      .then(() => {
        if (cancelled) return;
        const api = window.google?.accounts?.id;
        const host = containerRef.current;
        if (!api || !host) return;

        api.initialize({
          client_id: GOOGLE_CLIENT_ID,
          callback: async (response) => {
            if (!response.credential) {
              latestRef.current.onError("Google did not return a credential");
              return;
            }
            latestRef.current.onBusyChange?.(true);
            try {
              const auth = await googleLogin({
                credential: response.credential,
                city: latestRef.current.city,
                diet: latestRef.current.diet,
              });
              latestRef.current.onSuccess(auth);
            } catch (err) {
              latestRef.current.onError(
                err instanceof ApiError ? err.message : "Google sign-in failed"
              );
            } finally {
              latestRef.current.onBusyChange?.(false);
            }
          },
        });

        host.innerHTML = "";
        api.renderButton(host, {
          type: "standard",
          theme: "outline",
          size: "large",
          text: mode === "signup" ? "signup_with" : "signin_with",
          shape: "pill",
          width: Math.min(360, Math.max(240, host.parentElement?.clientWidth ?? 340)),
        });
        setScriptReady(true);
      })
      .catch(() => {
        if (!cancelled) setScriptError(true);
      });

    return () => {
      cancelled = true;
    };
  }, [mode]);

  if (!GOOGLE_CLIENT_ID || GOOGLE_CLIENT_ID.startsWith("replace-") || scriptError) {
    return (
      <div className="w-full">
        <button
          type="button"
          disabled
          className="flex w-full cursor-not-allowed items-center justify-center gap-2.5 rounded-full border border-[var(--border)] bg-[var(--surface)] px-5 py-2.5 text-sm font-semibold text-[var(--muted)] opacity-75"
        >
          <GoogleGlyph />
          {mode === "signup" ? "Sign up with Google" : "Sign in with Google"}
        </button>
        <p className="mt-1.5 text-center text-[11px] text-[var(--muted)]">
          {scriptError
            ? "Google Sign-In could not load right now."
            : "Set GOOGLE_CLIENT_ID & NEXT_PUBLIC_GOOGLE_CLIENT_ID to enable."}
        </p>
      </div>
    );
  }

  return (
    <div className={`flex w-full flex-col items-center ${disabled ? "pointer-events-none opacity-60" : ""}`}>
      <div ref={containerRef} className="flex min-h-[42px] w-full justify-center" />
      {!scriptReady && (
        <span className="mt-1 text-[11px] text-[var(--muted)]">Loading Google Sign-In...</span>
      )}
    </div>
  );
}

function GoogleGlyph() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true">
      <path
        fill="#4285F4"
        d="M23.5 12.27c0-.85-.08-1.68-.22-2.48H12v4.69h6.46a5.52 5.52 0 0 1-2.39 3.62v3h3.87c2.26-2.08 3.56-5.15 3.56-8.83z"
      />
      <path
        fill="#34A853"
        d="M12 24c3.24 0 5.95-1.07 7.94-2.9l-3.87-3c-1.07.72-2.45 1.15-4.07 1.15-3.13 0-5.78-2.11-6.73-4.96H1.27v3.1A12 12 0 0 0 12 24z"
      />
      <path
        fill="#FBBC05"
        d="M5.27 14.29A7.2 7.2 0 0 1 4.9 12c0-.8.14-1.57.37-2.29v-3.1H1.27A12 12 0 0 0 0 12c0 1.94.46 3.77 1.27 5.39l4-3.1z"
      />
      <path
        fill="#EA4335"
        d="M12 4.75c1.76 0 3.34.61 4.59 1.8l3.44-3.44C17.95 1.19 15.24 0 12 0A12 12 0 0 0 1.27 6.61l4 3.1C6.22 6.86 8.87 4.75 12 4.75z"
      />
    </svg>
  );
}
