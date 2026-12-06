import { useEffect, useRef, useState, type FormEvent } from "react";
import { useAuth } from "@/features/auth/AuthContext";
import { usePrivacy } from "@/lib/privacy";
import { loadProfile } from "@/lib/profile";
import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import { ArrowUp, FileText, Info, Mic, RotateCcw, Sparkles, Square } from "lucide-react";
import { dictationSupported, stopSpeaking, useDictation, type VoiceLang } from "@/lib/voice";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";
import type { ChatResponse, LanguageChoice, LifeStage } from "@/lib/types";
import { AnswerCard } from "./AnswerCard";
import { VisitNoteDialog } from "./VisitNoteDialog";
import { draftVisitNote, NOTE_FIELDS, type VisitNote } from "./visitNote";

interface Turn {
  id: number;
  question: string;
  language: LanguageChoice;
  includeTracker: boolean;
  allowLiveModel: boolean;
  anonymous: boolean;
  lifeStage: LifeStage | null;
  // Relevant earlier messages selected by the safety check, held in this chat only.
  history: string[];
  issuedTriage: { level: "SAME_DAY" | "EMERGENCY_NOW"; category: string | null } | null;
  response?: ChatResponse;
  error?: string;
  pending: boolean;
}

const LANGS: { value: LanguageChoice; label: string }[] = [
  { value: "auto", label: "Auto" },
  { value: "en", label: "English" },
  { value: "hi", label: "हिन्दी" },
  { value: "hinglish", label: "Hinglish" },
];

const SUGGESTIONS: Record<LanguageChoice, string[]> = {
  auto: [
    "What is a normal menstrual cycle length?",
    "PCOS ke symptoms kya hote hain?",
    "माहवारी में दर्द क्यों होता है?",
    "When should heavy periods be checked by a doctor?",
  ],
  en: [
    "What is a normal menstrual cycle length?",
    "What are common symptoms of PMS?",
    "What is endometriosis?",
    "Is bleeding during pregnancy always serious?",
  ],
  hi: ["सामान्य मासिक धर्म चक्र कितने दिनों का होता है?", "PCOS क्या है?", "रजोनिवृत्ति के दौरान क्या बदलाव आते हैं?", "गर्भावस्था में खून आना कितना गंभीर है?"],
  hinglish: ["Periods mein itna dard kyun hota hai?", "Heavy bleeding kab doctor ko dikhani chahiye?", "Irregular periods ki wajah kya ho sakti hai?", "PMS mein mood swings normal hain kya?"],
};

const LANG_ATTR: Record<string, string> = { en: "en", hi: "hi", hinglish: "en" };

export function AssistantPage() {
  const [params] = useSearchParams();
  const periodChange = params.get("topic") === "period-change";
  const [turns, setTurns] = useState<Turn[]>([]);
  const [language, setLanguage] = useState<LanguageChoice>(() => loadProfile().language ?? "auto");
  const [includeTracker, setIncludeTracker] = useState(false);
  const [allowLiveModel, setAllowLiveModel] = useState(!periodChange);
  const [anonChoice, setAnonymous] = useState(periodChange);
  const { authenticated } = useAuth();
  const appAnonymous = usePrivacy().anonymous || !authenticated;
  const anonymous = anonChoice || appAnonymous;
  const [lifeStage, setLifeStage] = useState<LifeStage | null>(() => (anonymous ? null : loadProfile().lifeStage ?? null));
  const [input, setInput] = useState("");
  const [voiceLang, setVoiceLang] = useState<VoiceLang>(() => {
    try {
      const saved = localStorage.getItem("ss.voiceLang");
      if (saved === "hi-IN" || saved === "en-IN") return saved;
    } catch {
      /* storage unavailable */
    }
    return loadProfile().language === "hi" ? "hi-IN" : "en-IN";
  });
  const [voiceNoticeSeen, setVoiceNoticeSeen] = useState(() => {
    try {
      return localStorage.getItem("ss.voiceNotice") === "1";
    } catch {
      return true;
    }
  });
  const dictation = useDictation(setInput);
  const canDictate = dictationSupported();
  function toggleVoiceLang() {
    const next: VoiceLang = voiceLang === "en-IN" ? "hi-IN" : "en-IN";
    setVoiceLang(next);
    try {
      localStorage.setItem("ss.voiceLang", next);
    } catch {
      /* storage unavailable */
    }
  }
  function toggleMic() {
    if (dictation.listening) return dictation.stop();
    stopSpeaking();
    dictation.start(voiceLang, input);
  }
  function dismissVoiceNotice() {
    setVoiceNoticeSeen(true);
    try {
      localStorage.setItem("ss.voiceNotice", "1");
    } catch {
      /* storage unavailable */
    }
  }
  const [visitDraft, setVisitDraft] = useState<{ fields: VisitNote; throughTurnId: number } | null>(null);
  const [visitNoteOpen, setVisitNoteOpen] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const idRef = useRef(0);

  const { data: health } = useQuery({ queryKey: ["health"], queryFn: api.health, retry: 1 });
  const { data: summary } = useQuery({ queryKey: ["tracker", "summary"], queryFn: api.summary, retry: 1, enabled: !anonymous });

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [turns.length, turns.map((t) => t.pending).join()]);

  // Suggestion links fill the composer so the user can choose whether to send.
  useEffect(() => {
    const q = params.get("q");
    if (q) setInput(q.slice(0, 1000));
  }, [params]);

  async function run(turn: Turn) {
    try {
      const response = await api.chat(turn.question, turn.language, turn.includeTracker, turn.lifeStage, turn.history, turn.anonymous, turn.allowLiveModel, turn.issuedTriage);
      setTurns((ts) => ts.map((t) => (t.id === turn.id ? { ...t, response, pending: false, error: undefined } : t)));
    } catch (err) {
      const message = err instanceof ApiError ? err.message : "Something went wrong. Please try again.";
      setTurns((ts) => ts.map((t) => (t.id === turn.id ? { ...t, pending: false, error: message } : t)));
    }
  }

  function ask(question: string) {
    if (dictation.listening) dictation.stop();
    const q = question.trim();
    if (q.length < 3 || turns.some((t) => t.pending)) return;
    const last = [...turns].reverse().find(t => t.response)?.response;
    const history = last?.triage?.safety_history ?? turns.map((t) => t.question).slice(-6);
    // The urgent advice already shown stays the floor, even if Live AI is switched off for this turn.
    const lastLevel = last?.triage?.level;
    const issuedTriage = lastLevel === "SAME_DAY" || lastLevel === "EMERGENCY_NOW"
      ? { level: lastLevel, category: last?.triage?.category ?? null }
      : null;
    const liveForTurn = allowLiveModel && health?.llm.configured === true;
    const turn: Turn = {
      id: ++idRef.current,
      question: q,
      language,
      includeTracker: includeTracker && !anonymous && liveForTurn,
      allowLiveModel: liveForTurn,
      anonymous,
      lifeStage,
      history,
      issuedTriage,
      pending: true,
    };
    setTurns((ts) => [...ts, turn]);
    setInput("");
    void run(turn);
  }

  function retry(turn: Turn) {
    setTurns((ts) => ts.map((t) => (t.id === turn.id ? { ...t, pending: true, error: undefined } : t)));
    void run(turn);
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    ask(input);
  }

  function openVisitNote() {
    const throughTurnId = turns[turns.length - 1].id;
    const newTurns = turns.filter(turn => turn.id > (visitDraft?.throughTurnId ?? 0));
    const fields = draftVisitNote(newTurns.map(turn => turn.question));
    if (visitDraft) {
      for (const { key } of NOTE_FIELDS) {
        fields[key] = [visitDraft.fields[key], fields[key]].filter(Boolean).join("\n");
      }
    }
    setVisitDraft({ fields, throughTurnId });
    setVisitNoteOpen(true);
  }

  function startNewChat() {
    stopSpeaking();
    setTurns([]);
    setInput("");
    setIncludeTracker(false);
    setLifeStage(anonymous ? null : loadProfile().lifeStage ?? null);
    setVisitNoteOpen(false);
    setVisitDraft(null);
  }

  const busy = turns.some((t) => t.pending);
  const indexMissing = health && !health.knowledge.index_ready;

  return (
    <div className="flex min-h-[calc(100dvh-9rem)] flex-col">
      <PageHeader
        eyebrow="Ask · Understand"
        title={periodChange ? "Something changed with my period" : "Your health questions, answered from trusted sources"}
        description={periodChange
          ? "Describe what changed in English, Hindi or Hinglish. You can use your messages to prepare a note for a doctor."
          : "Ask about your health in English, Hindi or Hinglish. Open the citations to read the sources behind the answer."}
      />

      {indexMissing && (
        <Notice tone="advisory" title="Knowledge index not built yet" className="mb-4">
          Run <code className="rounded bg-white px-1">python -m app.knowledge.ingest</code> in the backend folder, then restart the API.
        </Notice>
      )}

      <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-ivory-300 bg-white px-3 py-2.5 shadow-soft">
        <div role="radiogroup" aria-label="Answer language" className="flex rounded-xl bg-ivory-100 p-1">
          {LANGS.map((l) => (
            <button
              key={l.value}
              type="button"
              role="radio"
              aria-checked={language === l.value}
              onClick={() => setLanguage(l.value)}
              lang={l.value === "hi" ? "hi" : undefined}
              className={cn("rounded-lg px-3 py-1.5 text-sm font-medium transition-colors", language === l.value ? "bg-white text-plum-800 shadow-soft" : "text-ink-500 hover:text-ink-900")}
            >
              {l.label}
            </button>
          ))}
        </div>
        <label className="flex items-center gap-2 text-sm text-ink-700">
          <span>I am</span>
          <select
            aria-label="Life stage (optional, makes safety checks more accurate)"
            value={lifeStage ?? ""}
            onChange={(e) => setLifeStage((e.target.value || null) as LifeStage | null)}
            className="rounded-lg border border-ivory-300 bg-white px-2 py-1 text-sm text-ink-900"
          >
            <option value="">prefer not to say</option>
            <option value="pregnant">pregnant</option>
            <option value="postpartum">recently gave birth</option>
            <option value="not_pregnant">not pregnant</option>
          </select>
        </label>
        <label className="flex cursor-pointer items-center gap-2 text-sm text-ink-700" title="Ask without the app reading any of your records. Safety checks still run on what you type.">
          <input type="checkbox" className="size-4 accent-plum-700" checked={anonymous} disabled={appAnonymous} onChange={(e) => setAnonymous(e.target.checked)} />
          <span>Anonymous</span>
        </label>
        <label className="ml-auto flex cursor-pointer items-center gap-2 text-sm text-ink-700">
          <input
            type="checkbox"
            className="size-4 accent-plum-700"
            checked={includeTracker && !anonymous && allowLiveModel}
            disabled={anonymous || !allowLiveModel || !summary || summary.period_count === 0}
            onChange={(e) => setIncludeTracker(e.target.checked)}
          />
          <span>Use my tracker summary</span>
          <span className="group relative inline-flex">
            <Info className="size-4 text-ink-400" aria-hidden />
            <span role="tooltip" className="pointer-events-none absolute right-0 top-6 z-10 hidden w-64 rounded-xl border border-ivory-300 bg-white p-3 text-xs leading-relaxed text-ink-700 shadow-lift group-hover:block group-focus-within:block">
              Shares cycle statistics and symptom counts with the live AI provider. Your notes stay on SakhiSahay. {summary && summary.period_count === 0 ? "Log a period first to enable this." : ""}
            </span>
          </span>
        </label>
      </div>
      {health?.llm.configured && (
        <label className="mt-3 flex items-start gap-2 px-1 text-xs leading-relaxed text-ink-600">
          <input type="checkbox" className="mt-0.5 size-4 shrink-0 accent-plum-700" checked={allowLiveModel} onChange={(e) => setAllowLiveModel(e.target.checked)} />
          <span>
            Use live AI. Your question is sent to {health.llm.provider === "groq" ? "Groq" : "Google Gemini"} when a live answer is generated, including in anonymous mode.
            Turn this off to use source excerpts and prepared guidance.
          </span>
        </label>
      )}

      {turns.length > 0 && <button type="button" disabled={busy} className="mt-3 self-end text-sm font-medium text-plum-700 underline" onClick={startNewChat}>Start a new chat</button>}
      <div className="flex-1 space-y-6 py-6">
        {turns.length === 0 && (
          <div className="animate-rise mx-auto max-w-2xl text-center">
            <div className="mx-auto mb-4 flex size-14 items-center justify-center rounded-3xl bg-plum-100 text-plum-700">
              <Sparkles className="size-6" aria-hidden />
            </div>
            <h2 className="text-xl font-semibold text-ink-900">{periodChange ? "What have you noticed?" : "Namaste. What would you like to understand today?"}</h2>
            <p className="mt-2 text-sm text-ink-500">{periodChange ? "Start with what feels different and when you first noticed it." : "Ask in English, Hindi or Hinglish. Try one of these:"}</p>
            {!periodChange && <div className="mt-5 grid gap-2 sm:grid-cols-2">
              {SUGGESTIONS[language].map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => ask(s)}
                  className="rounded-2xl border border-ivory-300 bg-white px-4 py-3 text-left text-sm text-ink-700 shadow-soft transition-colors hover:border-plum-300 hover:text-plum-800"
                >
                  {s}
                </button>
              ))}
            </div>}
          </div>
        )}

        {turns.map((turn) => (
          <article key={turn.id} className="animate-rise space-y-3" aria-busy={turn.pending}>
            <div className="flex justify-end">
              <p className="max-w-[85%] whitespace-pre-wrap [overflow-wrap:anywhere] rounded-3xl rounded-br-lg bg-plum-700 px-5 py-3 text-[0.95rem] leading-relaxed text-white shadow-soft sm:max-w-[70%]">{turn.question}</p>
            </div>
            <div className="max-w-full lg:max-w-[88%]">
              {turn.pending && (
                <div className="card inline-flex items-center gap-3 px-5 py-4 text-sm text-ink-500" role="status">
                  <span className="flex gap-1" aria-hidden>
                    <span className="typing-dot size-2 rounded-full bg-plum-400" />
                    <span className="typing-dot size-2 rounded-full bg-plum-400" />
                    <span className="typing-dot size-2 rounded-full bg-plum-400" />
                  </span>
                  Searching sources and composing an answer...
                </div>
              )}
              {turn.error && (
                <Notice tone="advisory" title="Could not get an answer">
                  <p>{turn.error}</p>
                  <Button variant="secondary" size="sm" className="mt-2" onClick={() => retry(turn)}>
                    <RotateCcw className="size-3.5" aria-hidden /> Retry
                  </Button>
                </Notice>
              )}
              {turn.response && <AnswerCard response={turn.response} lang={LANG_ATTR[turn.response.language_used]} speakId={`turn-${turn.id}`} />}
            </div>
          </article>
        ))}
        {turns.length > 0 && !busy && (
          <Button type="button" variant="secondary" size="sm" onClick={openVisitNote}>
            <FileText className="size-4" aria-hidden /> Prepare a note for my doctor
          </Button>
        )}
        <div ref={bottomRef} />
      </div>

      <form onSubmit={onSubmit} className="sticky bottom-20 z-30 lg:bottom-4">
        <div className="flex items-end gap-2 rounded-3xl border border-ivory-300 bg-white p-2 shadow-lift">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault();
                ask(input);
              }
            }}
            rows={1}
            wrap="soft"
            maxLength={1000}
            placeholder={dictation.listening ? (voiceLang === "hi-IN" ? "बोलिए…" : "Listening…") : "Ask a health question…"}
            aria-label="Your question"
            className="max-h-40 min-h-11 min-w-0 flex-1 resize-none overflow-x-hidden overflow-y-auto whitespace-pre-wrap [overflow-wrap:anywhere] [field-sizing:content] bg-transparent px-3 py-2.5 text-[0.95rem] text-ink-900 placeholder:text-ink-300 focus:outline-none"
          />
          {canDictate && (
            <div className="flex shrink-0 items-center gap-1">
              <button
                type="button"
                onClick={toggleVoiceLang}
                aria-label={voiceLang === "hi-IN" ? "Voice language: Hindi. Switch to English" : "Voice language: English. Switch to Hindi"}
                className="h-8 min-w-9 rounded-full px-2 text-xs font-semibold text-ink-500 ring-1 ring-ivory-300 hover:bg-ivory-200"
              >
                {voiceLang === "hi-IN" ? "हिं" : "EN"}
              </button>
              <button
                type="button"
                onClick={toggleMic}
                aria-pressed={dictation.listening}
                aria-label={dictation.listening ? "Stop voice typing" : "Speak your question"}
                className={cn(
                  "relative flex size-11 items-center justify-center rounded-2xl transition-colors",
                  dictation.listening ? "bg-rose-500 text-white" : "text-plum-700 hover:bg-plum-50",
                )}
              >
                {dictation.listening && <span className="absolute inset-0 animate-ping rounded-2xl bg-rose-500/40 motion-reduce:hidden" aria-hidden />}
                {dictation.listening ? <Square className="relative size-4 fill-current" aria-hidden /> : <Mic className="size-5" aria-hidden />}
              </button>
            </div>
          )}
          <Button type="submit" size="md" disabled={busy || input.trim().length < 3} aria-label="Send question" className="h-11 w-11 shrink-0 rounded-2xl px-0">
            <ArrowUp className="size-5" aria-hidden />
          </Button>
        </div>
        {dictation.error && (
          <p role="alert" className="mt-2 px-2 text-center text-xs text-danger-800">
            {dictation.error}
          </p>
        )}
        {canDictate && dictation.listening && !voiceNoticeSeen && (
          <p className="mt-2 flex flex-wrap items-center justify-center gap-2 px-2 text-center text-xs text-ink-500">
            Voice typing uses your browser's speech service (in Chrome, Google's), not SakhiSahay. Type instead if you prefer.
            <button type="button" onClick={dismissVoiceNotice} className="font-semibold text-plum-700 underline underline-offset-2">
              OK
            </button>
          </p>
        )}
        <p className="mt-2 px-2 text-center text-[0.7rem] leading-relaxed text-ink-400">
          Educational information only, from cited public sources. Not a diagnosis. In an emergency contact local emergency services.
        </p>
      </form>
      {visitNoteOpen && visitDraft && (
        <VisitNoteDialog
          note={visitDraft.fields}
          onChange={fields => setVisitDraft({ ...visitDraft, fields })}
          onClose={() => setVisitNoteOpen(false)}
        />
      )}
    </div>
  );
}
