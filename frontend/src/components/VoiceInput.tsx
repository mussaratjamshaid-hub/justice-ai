import clsx from "clsx";
import { Mic, MicOff, Square } from "lucide-react";
import { useEffect, useRef, useState } from "react";

/**
 * Voice input via the browser Web Speech API (SpeechRecognition).
 * Urdu (ur-PK) and English (en-US). The transcript is handed to the parent
 * so the user reviews/edits it in the text box BEFORE anything is submitted.
 * Responses stay text-based. If the browser has no speech recognition, we
 * say so honestly instead of faking a result.
 */

interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  start: () => void;
  stop: () => void;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: ((e: { error?: string }) => void) | null;
  onend: (() => void) | null;
}

function recognitionCtor(): (new () => SpeechRecognitionLike) | null {
  const w = window as unknown as Record<string, unknown>;
  return (w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null) as
    | (new () => SpeechRecognitionLike)
    | null;
}

export function voiceSupported(): boolean {
  return typeof window !== "undefined" && recognitionCtor() !== null;
}

export default function VoiceInput({
  onTranscript,
  disabled,
}: {
  onTranscript: (text: string) => void;
  disabled?: boolean;
}) {
  const [lang, setLang] = useState<"ur-PK" | "en-US">("ur-PK");
  const [listening, setListening] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const recRef = useRef<SpeechRecognitionLike | null>(null);
  const supported = voiceSupported();

  useEffect(() => () => recRef.current?.stop(), []);

  if (!supported) {
    return (
      <span className="flex items-center gap-1.5 text-[11px] text-mist-500" title="Voice input needs a browser with speech recognition (e.g. Chrome or Edge).">
        <MicOff size={13} /> Voice input is not supported in this browser — please type instead.
      </span>
    );
  }

  const toggle = () => {
    if (listening) {
      recRef.current?.stop();
      return;
    }
    const Ctor = recognitionCtor();
    if (!Ctor) return;
    const rec = new Ctor();
    rec.lang = lang;
    rec.interimResults = false;
    rec.continuous = false;
    rec.onresult = (e) => {
      const text = Array.from(e.results).map((r) => r[0]?.transcript ?? "").join(" ").trim();
      if (text) onTranscript(text);
    };
    rec.onerror = (e) => {
      setListening(false);
      setError(
        e.error === "not-allowed"
          ? "Microphone permission was denied. Allow microphone access in your browser to use voice input."
          : "Voice recognition stopped. Please try again or type your question.",
      );
    };
    rec.onend = () => setListening(false);
    recRef.current = rec;
    setError(null);
    try {
      rec.start();
      setListening(true);
    } catch {
      setError("Could not start voice recognition. Please try again or type your question.");
    }
  };

  return (
    <span className="flex flex-wrap items-center gap-2">
      <span className="flex rounded-lg border border-white/10 p-0.5 text-[11px]">
        {([["ur-PK", "اردو"], ["en-US", "English"]] as const).map(([code, label]) => (
          <button key={code} type="button" onClick={() => setLang(code)}
            className={clsx("rounded-md px-2 py-0.5 transition", lang === code ? "bg-teal-500/20 text-teal-100" : "text-mist-400")}>
            {label}
          </button>
        ))}
      </span>
      <button type="button" onClick={toggle} disabled={disabled}
        className={clsx("btn-sm btn", listening ? "btn-danger" : "btn-ghost")}
        aria-label={listening ? "Stop voice input" : "Start voice input"}>
        {listening ? <><Square size={13} /> Stop</> : <><Mic size={14} /> Speak</>}
      </button>
      {listening && <span className="animate-pulse text-[11px] text-teal-300">Listening… speak now, then review the text before sending.</span>}
      {error && <span className="text-[11px] text-rose-300">{error}</span>}
    </span>
  );
}
