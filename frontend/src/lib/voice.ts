/**
 * Voice: dictation with the browser's speech recognition and read-aloud with speech synthesis.
 * Nothing is sent to SakhiSahay's server as audio. Recognition is done by the browser's own service
 * (in Chrome that service is Google's), so the UI says so before the first use.
 */
import { useCallback, useEffect, useRef, useState } from "react";

export type VoiceLang = "en-IN" | "hi-IN";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyRecognition = any;

function recognitionCtor(): (new () => AnyRecognition) | null {
  const w = window as unknown as { SpeechRecognition?: new () => AnyRecognition; webkitSpeechRecognition?: new () => AnyRecognition };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null;
}

export const dictationSupported = () => typeof window !== "undefined" && recognitionCtor() !== null;
export const speechSupported = () => typeof window !== "undefined" && "speechSynthesis" in window;

/** Speak-to-type. `onText` receives the full transcript so far (final + interim). */
export function useDictation(onText: (text: string) => void) {
  const rec = useRef<AnyRecognition>(null);
  const [listening, setListening] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const stop = useCallback(() => {
    rec.current?.stop();
  }, []);

  const start = useCallback(
    (lang: VoiceLang, prefix = "") => {
      const Ctor = recognitionCtor();
      if (!Ctor) return;
      rec.current?.abort();
      const r = new Ctor();
      r.lang = lang;
      r.interimResults = true;
      r.continuous = false;
      r.maxAlternatives = 1;
      let finalText = "";
      r.onresult = (e: AnyRecognition) => {
        let interim = "";
        for (let i = e.resultIndex; i < e.results.length; i++) {
          const t = e.results[i][0].transcript;
          if (e.results[i].isFinal) finalText += t;
          else interim += t;
        }
        onText((prefix ? prefix.trimEnd() + " " : "") + (finalText + interim).trim());
      };
      r.onerror = (e: AnyRecognition) => {
        const code = e?.error as string;
        setError(
          code === "not-allowed" || code === "service-not-allowed"
            ? "Microphone access was blocked. Allow it in the browser's site settings, or type instead."
            : code === "no-speech"
              ? "Didn't catch that. Tap the mic and speak again."
              : code === "network"
                ? "Voice typing needs an internet connection."
                : "Voice typing stopped. Please try again.",
        );
      };
      r.onend = () => setListening(false);
      rec.current = r;
      setError(null);
      setListening(true);
      try {
        r.start();
      } catch {
        setListening(false);
      }
    },
    [onText],
  );

  useEffect(() => () => rec.current?.abort(), []);
  return { listening, error, start, stop, clearError: () => setError(null) };
}

/** Strip markdown, citation markers and links so the answer reads naturally. */
export function speakableText(markdown: string): string {
  return markdown
    .replace(/\[S?\d{1,2}\]/g, "")
    .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
    .replace(/https?:\/\/\S+/g, "")
    .replace(/[*_#>`|]/g, "")
    .replace(/^\s*[-•]\s+/gm, "")
    .replace(/\s+\n/g, "\n")
    .replace(/[ \t]{2,}/g, " ")
    .trim();
}

function pickVoice(lang: VoiceLang): SpeechSynthesisVoice | null {
  const voices = window.speechSynthesis.getVoices();
  const base = lang.split("-")[0];
  return (
    voices.find((v) => v.lang === lang) ??
    voices.find((v) => v.lang.replace("_", "-").toLowerCase() === lang.toLowerCase()) ??
    voices.find((v) => v.lang.toLowerCase().startsWith(base)) ??
    null
  );
}

/** Whether this device has a voice for the language (Hindi voices are missing on some desktops). */
export function useVoiceAvailable(lang: VoiceLang) {
  const [ok, setOk] = useState(() => speechSupported() && (lang === "en-IN" || !!pickVoice(lang)));
  useEffect(() => {
    if (!speechSupported()) return;
    const check = () => setOk(lang === "en-IN" || !!pickVoice(lang));
    check();
    window.speechSynthesis.addEventListener("voiceschanged", check);
    return () => window.speechSynthesis.removeEventListener("voiceschanged", check);
  }, [lang]);
  return ok;
}

let speakingId: string | null = null;
const listeners = new Set<() => void>();
const notify = () => listeners.forEach((l) => l());

/** Read text aloud in sentence-sized pieces (long single utterances get cut off in Chrome). */
export function speak(id: string, text: string, lang: VoiceLang) {
  const synth = window.speechSynthesis;
  synth.cancel();
  const voice = pickVoice(lang);
  const parts = text.match(/[^.!?।\n]+[.!?।]?/g)?.map((p) => p.trim()).filter(Boolean) ?? [text];
  speakingId = id;
  notify();
  parts.forEach((part, i) => {
    const u = new SpeechSynthesisUtterance(part);
    u.lang = lang;
    if (voice) u.voice = voice;
    u.rate = 0.95;
    if (i === parts.length - 1) {
      u.onend = () => {
        if (speakingId === id) {
          speakingId = null;
          notify();
        }
      };
    }
    synth.speak(u);
  });
}

export function stopSpeaking() {
  if (speechSupported()) window.speechSynthesis.cancel();
  speakingId = null;
  notify();
}

export function useSpeaking(id: string) {
  const [on, setOn] = useState(speakingId === id);
  useEffect(() => {
    const l = () => setOn(speakingId === id);
    listeners.add(l);
    return () => {
      listeners.delete(l);
    };
  }, [id]);
  return on;
}
