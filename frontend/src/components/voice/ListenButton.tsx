import { Square, Volume2 } from "lucide-react";
import { speak, speakableText, speechSupported, stopSpeaking, useSpeaking, useVoiceAvailable, type VoiceLang } from "@/lib/voice";

/** Read an answer aloud. Hindi uses a Hindi voice; English and Hinglish an Indian English voice. */
export function ListenButton({ id, text, language }: { id: string; text: string; language: "en" | "hi" | "hinglish" }) {
  const lang: VoiceLang = language === "hi" ? "hi-IN" : "en-IN";
  const speaking = useSpeaking(id);
  const available = useVoiceAvailable(lang);
  if (!speechSupported()) return null;
  return (
    <button
      type="button"
      disabled={!available}
      title={available ? undefined : "This device has no Hindi voice installed"}
      onClick={() => (speaking ? stopSpeaking() : speak(id, speakableText(text), lang))}
      aria-pressed={speaking}
      className="inline-flex h-8 items-center gap-1.5 rounded-full px-3 text-xs font-medium text-plum-700 ring-1 ring-plum-200 transition-colors hover:bg-plum-50 disabled:cursor-not-allowed disabled:opacity-40"
    >
      {speaking ? <Square className="size-3.5 fill-current" aria-hidden /> : <Volume2 className="size-4" aria-hidden />}
      {speaking ? "Stop" : "Listen"}
    </button>
  );
}
