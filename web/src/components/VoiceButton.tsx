"use client";

import { useEffect, useRef, useState } from "react";

interface SpeechRecEvent {
  results: ArrayLike<ArrayLike<{ transcript: string }>>;
}

interface SpeechRecInstance {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  onresult: ((e: SpeechRecEvent) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

type SpeechRecCtor = new () => SpeechRecInstance;

function getSpeechRecognition(): SpeechRecCtor | null {
  if (typeof window === "undefined") return null;
  const w = window as unknown as {
    SpeechRecognition?: SpeechRecCtor;
    webkitSpeechRecognition?: SpeechRecCtor;
  };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null;
}

/**
 * Bonus 11C: Client-side Web Speech API voice input (en-IN / hi-IN).
 * Transcript populates the chat input and NEVER bypasses explicit ConfirmationCard approval.
 */
export function VoiceButton({
  onTranscript,
  disabled,
}: {
  onTranscript: (text: string) => void;
  disabled?: boolean;
}) {
  const [supported, setSupported] = useState(false);
  const [listening, setListening] = useState(false);
  const [lang, setLang] = useState<"en-IN" | "hi-IN">("en-IN");
  const recRef = useRef<SpeechRecInstance | null>(null);

  useEffect(() => {
    setSupported(getSpeechRecognition() !== null);
    return () => {
      try {
        recRef.current?.stop();
      } catch {
        // ignore stop errors on unmount
      }
    };
  }, []);

  if (!supported) {
    return (
      <button
        type="button"
        disabled
        title="Voice input requires Chrome or Edge (Web Speech API)"
        className="shrink-0 rounded-[10px] border border-[var(--border)] bg-[var(--bg)] px-2.5 py-2 text-xs text-[var(--muted)] opacity-50"
        aria-label="Voice input unsupported in this browser"
      >
        🎤
      </button>
    );
  }

  function toggleListen() {
    if (listening) {
      recRef.current?.stop();
      setListening(false);
      return;
    }
    const Ctor = getSpeechRecognition();
    if (!Ctor) return;
    const rec = new Ctor();
    rec.lang = lang;
    rec.interimResults = false;
    rec.maxAlternatives = 1;
    rec.onresult = (evt) => {
      const text = evt.results?.[0]?.[0]?.transcript ?? "";
      if (text.trim()) onTranscript(text.trim());
    };
    rec.onerror = () => setListening(false);
    rec.onend = () => setListening(false);
    recRef.current = rec;
    setListening(true);
    rec.start();
  }

  return (
    <div className="flex shrink-0 items-center gap-1">
      <button
        type="button"
        onClick={() => setLang((prev) => (prev === "en-IN" ? "hi-IN" : "en-IN"))}
        title="Switch voice language between English (India) and Hinglish/Hindi"
        className="font-mono-code hidden rounded-[8px] border border-[var(--border)] bg-[var(--bg)] px-2 py-2 text-[10px] font-semibold text-[var(--muted)] hover:text-[var(--text)] sm:inline-flex"
      >
        {lang === "en-IN" ? "EN" : "HI"}
      </button>
      <button
        type="button"
        disabled={disabled}
        onClick={toggleListen}
        aria-pressed={listening}
        aria-label={listening ? "Stop voice input" : "Start voice input"}
        title={listening ? "Listening... click to stop" : `Speak in ${lang}`}
        className={`shrink-0 rounded-[10px] border px-2.5 py-2 text-xs font-semibold transition disabled:opacity-50 ${
          listening
            ? "border-[var(--danger)] bg-[#fff5f5] text-[var(--danger)]"
            : "border-[var(--border)] bg-[var(--bg)] text-[var(--text)] hover:bg-[var(--surface-warm)]"
        }`}
      >
        {listening ? "● Rec" : "🎤"}
      </button>
    </div>
  );
}
