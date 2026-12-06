import { useMemo, useState } from "react";
import { ListenButton } from "@/components/voice/ListenButton";
import ReactMarkdown from "react-markdown";
import { ChevronDown, ExternalLink, Languages, Sparkles, SearchX, ScrollText, ShieldCheck, Siren } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Notice } from "@/components/ui/Notice";
import { api } from "@/lib/api";
import { cn } from "@/lib/cn";
import type { ChatResponse, Language, SourceRef, TriageInfo } from "@/lib/types";

const SWITCH_LANGS: { value: Language; label: string }[] = [
  { value: "en", label: "English" },
  { value: "hinglish", label: "Hinglish" },
  { value: "hi", label: "हिंदी" },
];

const PUBLISHER_TONE: Record<string, "plum" | "lavender" | "sage" | "rose" | "neutral"> = {
  "World Health Organization": "plum",
  "NHS (UK)": "lavender",
  "US CDC": "sage",
};

function publisherTone(publisher: string) {
  return PUBLISHER_TONE[publisher] ?? (publisher.includes("India") ? "rose" : "neutral");
}

function ModeBadge({ response }: { response: ChatResponse }) {
  if (response.mode === "triage_template") {
    return (
      <Badge tone="rose" icon={<Siren className="size-3" aria-hidden />}>
        Safety guidance (pre-written, not AI-generated)
      </Badge>
    );
  }
  if (response.mode === "llm") {
    return (
      <Badge tone="sage" icon={<Sparkles className="size-3" aria-hidden />}>
        Live answer · {response.model}
      </Badge>
    );
  }
  if (response.mode === "retrieval_only") {
    return (
      <Badge tone="amber" icon={<ScrollText className="size-3" aria-hidden />}>
        Source excerpts
      </Badge>
    );
  }
  if (response.mode === "curated_guidance") {
    return <Badge tone="lavender" icon={<ScrollText className="size-3" aria-hidden />}>Prepared guidance</Badge>;
  }
  return (
    <Badge tone="neutral" icon={<SearchX className="size-3" aria-hidden />}>
      Not covered by sources
    </Badge>
  );
}

const LEVEL_LABEL = {
  EMERGENCY_NOW: "Emergency - get help now",
  SAME_DAY: "See a doctor today",
  SEE_DOCTOR: "See a doctor (not urgent)",
  ROUTINE: "General information",
} as const;
const SIGNAL_SOURCE_LABEL = {
  text: "your words",
  semantic: "similar meaning",
  context: "your profile / tracker",
  conversation: "an earlier message",
  learned: "safety classifier",
  llm: "AI safety check",
} as const;

function WhyThisDecision({ triage }: { triage: TriageInfo }) {
  const [open, setOpen] = useState(false);
  if (triage.level === "ROUTINE" && triage.signals.length === 0) return null;
  return (
    <div className="border-t border-ivory-200">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        className="flex w-full items-center justify-between px-5 py-3 text-sm font-medium text-plum-800 hover:bg-plum-50/60"
      >
        <span>Why this safety decision? ({LEVEL_LABEL[triage.level]})</span>
        <ChevronDown className={cn("size-4 transition-transform", open && "rotate-180")} aria-hidden />
      </button>
      {open && (
        <div className="space-y-2 px-5 pb-4 text-sm text-ink-700">
          <p>
            SakhiSahay checks every message for warning signs before answering, using rules based on NHS guidance and a second-opinion classifier that can only raise the level.
            {triage.category ? ` Rule matched: ${triage.category.replace(/_/g, " ")}.` : ""}
          </p>
          <ul className="list-disc space-y-1 pl-5">
            {triage.signals.map((s) => (
              <li key={`${s.signal}-${s.source}`}>
                <span className="font-medium">{s.signal.replace(/_/g, " ")}</span>{" "}
                <span className="text-ink-500">
                  (from {SIGNAL_SOURCE_LABEL[s.source]}: {s.evidence})
                </span>
              </li>
            ))}
          </ul>
          {triage.carried_from_earlier && (
            <p className="text-xs text-ink-500">
              This level comes from what you said earlier in this chat. Advice about warning signs does not change because of
              what others say or because time has passed.
            </p>
          )}
          {triage.symptom_eased && <p className="text-xs text-ink-500">You reported improvement. The recommendation for this message is to get checked today.</p>}
          {triage.barriers.length > 0 && (
            <p className="text-xs text-ink-500">Your concerns that were answered: {triage.barriers.join(", ")}.</p>
          )}
          {triage.post_check && <p className="text-xs text-ink-500">The answer itself also mentioned urgent care, so a reminder was added.</p>}
          {triage.source_url && (
            <a href={triage.source_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 text-plum-700 underline underline-offset-2">
              {triage.source_label ?? "Source"} <ExternalLink className="size-3.5" aria-hidden />
            </a>
          )}
        </div>
      )}
    </div>
  );
}

const STRENGTH_LABEL = { strong: "Strong source match", moderate: "Moderate source match", weak: "Weak source match", none: "No matching source" } as const;
const STRENGTH_TONE = { strong: "sage", moderate: "lavender", weak: "amber", none: "neutral" } as const;

function SourceItem({ source, highlighted }: { source: SourceRef; highlighted: boolean }) {
  const [open, setOpen] = useState(false);
  return (
    <li id={`src-${source.source_id}-${source.ref}`} className={cn("rounded-xl border bg-white transition-colors", highlighted ? "border-plum-300 bg-plum-50/40" : "border-ivory-300")}>
      <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open} className="flex w-full items-start gap-3 px-3.5 py-3 text-left">
        <span className="mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full bg-plum-700 text-[0.7rem] font-semibold text-white">{source.ref}</span>
        <span className="min-w-0 flex-1">
          <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <Badge tone={publisherTone(source.publisher)}>{source.publisher}</Badge>
            {source.cited ? <Badge tone="sage">cited</Badge> : <Badge tone="neutral">retrieved</Badge>}
          </span>
          <span className="mt-1 block text-sm font-medium text-ink-900">{source.title}</span>
          {source.section && <span className="block text-xs text-ink-500">Section: {source.section}</span>}
        </span>
        <ChevronDown className={cn("mt-1 size-4 shrink-0 text-ink-400 transition-transform", open && "rotate-180")} aria-hidden />
      </button>
      {open && (
        <div className="border-t border-ivory-200 px-3.5 py-3 text-sm">
          {source.excerpt && <p className="italic leading-relaxed text-ink-700">{source.score === null ? source.excerpt : `“${source.excerpt}”`}</p>}
          <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1 text-xs text-ink-500">
            <dt>Document type</dt>
            <dd className="text-ink-700">{source.doc_type.replace("_", " ")}</dd>
            {source.score !== null && (
              <>
                <dt>Retrieval similarity</dt>
                <dd className="text-ink-700">{source.score.toFixed(3)}</dd>
              </>
            )}
            {source.updated_date && (
              <>
                <dt>Page date</dt>
                <dd className="text-ink-700">{source.updated_date}</dd>
              </>
            )}
            <dt>Accessed</dt>
            <dd className="text-ink-700">{source.accessed_date ?? "-"}</dd>
          </dl>
          <a href={source.url} target="_blank" rel="noreferrer" className="mt-3 inline-flex items-center gap-1.5 text-sm font-medium text-plum-700 underline decoration-plum-300 underline-offset-2">
            Open original source <ExternalLink className="size-3.5" aria-hidden />
          </a>
        </div>
      )}
    </li>
  );
}

export function AnswerCard({ response, lang, speakId }: { response: ChatResponse; lang: string; speakId?: string }) {
  const [activeLang, setActiveLang] = useState<Language>(response.language_used);
  const [translations, setTranslations] = useState<Partial<Record<Language, string>>>(() => ({
    [response.language_used]: response.answer,
  }));
  const [translating, setTranslating] = useState(false);
  const [translateNote, setTranslateNote] = useState<string | null>(null);

  const displayedAnswer = translations[activeLang] ?? response.answer;

  async function switchLanguage(target: Language) {
    if (target === activeLang || translating) return;
    setTranslateNote(null);
    if (translations[target]) {
      setActiveLang(target);
      return;
    }
    setTranslating(true);
    try {
      const res = await api.translateAnswer(response.answer, target, true);
      if (res.fallback_reason) {
        setTranslateNote(res.fallback_reason);
      } else {
        setTranslations((prev) => ({ ...prev, [target]: res.translated_text }));
        setActiveLang(target);
      }
    } catch {
      setTranslateNote("Could not switch language right now.");
    } finally {
      setTranslating(false);
    }
  }

  const listen = speakId ? (
    <ListenButton
      id={speakId}
      text={response.mode === "triage_template" ? `${response.triage?.title ?? ""}. ${displayedAnswer}` : displayedAnswer}
      language={activeLang}
    />
  ) : null;
  const [highlight, setHighlight] = useState<number | null>(null);
  const [showSources, setShowSources] = useState(response.mode !== "llm");

  const markdown = useMemo(() => displayedAnswer.replace(/\[S(\d{1,2})\]/g, (_m, n) => `[${n}](#cite-${n})`), [displayedAnswer]);
  const urgent = response.safety.notices.filter((n) => n.level === "urgent");
  const advisory = response.safety.notices.filter((n) => n.level === "advisory");

  if (response.mode === "triage_template") {
    return (
      <div className="space-y-3">
        <Notice tone={response.triage?.level === "SAME_DAY" ? "advisory" : "urgent"} title={response.triage?.title ?? "Please get help now"}>
          <span lang={lang}>{response.answer}</span>
          {response.triage?.source_url && (
            <>
              {" "}
              <a className="underline underline-offset-2" href={response.triage.source_url} target="_blank" rel="noreferrer">
                {response.triage.source_label ?? "Source"}
              </a>
            </>
          )}
        </Notice>
        <div className="card overflow-hidden">
          <div className="flex flex-wrap items-center gap-2 border-b border-ivory-200 bg-ivory-50/70 px-5 py-3">
            <ModeBadge response={response} />
            <span className="ml-auto flex items-center gap-3 text-xs text-ink-400">{listen}{(response.latency_ms / 1000).toFixed(1)} s</span>
          </div>
          {advisory.length > 0 && (
            <div className="space-y-2 px-5 py-4">
              {advisory.map((n) => (
                <Notice key={n.title} tone="advisory" title={n.title}>
                  {n.message}
                </Notice>
              ))}
            </div>
          )}
          {response.triage && <WhyThisDecision triage={response.triage} />}

        {!!response.further_reading?.length && (
          <div className="border-t border-ivory-200 px-5 py-3">
            <p className="text-xs font-medium text-ink-700">Read the Indian guideline</p>
            <ul className="mt-1 space-y-1">
              {response.further_reading.map((r) => (
                <li key={r.id} className="text-sm">
                  <a href={r.url} target="_blank" rel="noopener noreferrer" className="font-medium text-plum-800 underline decoration-plum-300 underline-offset-2">
                    {r.title}
                  </a>
                  <span className="text-xs text-ink-500"> · {r.publisher}</span>
                </li>
              ))}
            </ul>
            <p className="mt-1 text-xs text-ink-400">Linked for further reading only; this answer was not written from it.</p>
          </div>
        )}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {urgent.map((n) => (
        <Notice key={n.title} tone="urgent" title={n.title}>
          {n.message}
          {n.source_url && (
            <>
              {" "}
              <a className="underline underline-offset-2" href={n.source_url} target="_blank" rel="noreferrer">
                {n.source_label ?? "Source"}
              </a>
            </>
          )}
        </Notice>
      ))}

      <div className="card overflow-hidden">
        <div className="flex flex-wrap items-center gap-2 border-b border-ivory-200 bg-ivory-50/70 px-5 py-3">
          <ModeBadge response={response} />
          {response.mode === "llm" && <Badge tone={STRENGTH_TONE[response.evidence_strength]}>{STRENGTH_LABEL[response.evidence_strength]}</Badge>}
          {response.tracker_context_used && (
            <Badge tone="rose" icon={<ShieldCheck className="size-3" aria-hidden />}>
              Used your tracker summary
            </Badge>
          )}
          {(response.mode === "llm" || response.mode === "curated_guidance") && (
            <div className="inline-flex items-center gap-1 rounded-full border border-ivory-300 bg-white px-2 py-0.5 text-[0.7rem]" role="group" aria-label="Switch answer language">
              <Languages className="size-3 text-plum-600" aria-hidden />
              {SWITCH_LANGS.map((opt) => (
                <button
                  key={opt.value}
                  type="button"
                  disabled={translating}
                  onClick={() => switchLanguage(opt.value)}
                  aria-pressed={activeLang === opt.value}
                  className={cn(
                    "rounded-full px-2 py-0.5 font-medium transition-colors",
                    activeLang === opt.value ? "bg-plum-700 text-white" : "text-ink-600 hover:bg-plum-50",
                  )}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          )}
          <span className="ml-auto flex items-center gap-3 text-xs text-ink-400">{listen}{(response.latency_ms / 1000).toFixed(1)} s</span>
        </div>

        <div className="px-5 py-4" lang={activeLang === "hi" ? "hi" : lang}>
          {translating && <p className="mb-2 text-xs text-plum-700">Switching language…</p>}
          {translateNote && <p className="mb-2 text-xs text-amber-700">{translateNote}</p>}
          <div className="prose-answer">
            <ReactMarkdown
              components={{
                a: ({ href, children }) => {
                  if (href?.startsWith("#cite-")) {
                    const n = Number(href.replace("#cite-", ""));
                    if (!response.sources.some((source) => source.ref === n && source.cited)) return <>{children}</>;
                    return (
                      <button
                        type="button"
                        onClick={() => {
                          setShowSources(true);
                          setHighlight(n);
                        }}
                        className="mx-0.5 inline-flex size-5 -translate-y-1 items-center justify-center rounded-full bg-plum-100 align-middle text-[0.68rem] font-semibold text-plum-800 hover:bg-plum-200"
                        aria-label={`Show source ${n}`}
                      >
                        {children}
                      </button>
                    );
                  }
                  if (!(response.mode === "retrieval_only" && href === "https://www.mha.gov.in/emergency-response-support-system-erss") && !response.sources.some((source) => source.url === href)) return <>{children}</>;
                  return (
                    <a href={href} target="_blank" rel="noreferrer">
                      {children}
                    </a>
                  );
                },
              }}
            >
              {markdown}
            </ReactMarkdown>
          </div>
          {response.fallback_reason && <p className="mt-3 text-xs text-ink-400">{response.fallback_reason}</p>}
        </div>

        {advisory.length > 0 && (
          <div className="space-y-2 px-5 pb-4">
            {advisory.map((n) => (
              <Notice key={n.title} tone="advisory" title={n.title}>
                {n.message}
                {n.source_url && (
                  <>
                    {" "}
                    <a className="underline underline-offset-2" href={n.source_url} target="_blank" rel="noreferrer">
                      {n.source_label ?? "Source"}
                    </a>
                  </>
                )}
              </Notice>
            ))}
          </div>
        )}

        {response.triage && <WhyThisDecision triage={response.triage} />}

        {response.sources.length > 0 && (
          <div className="border-t border-ivory-200">
            <button
              type="button"
              onClick={() => setShowSources((s) => !s)}
              aria-expanded={showSources}
              className="flex w-full items-center justify-between px-5 py-3 text-sm font-medium text-plum-800 hover:bg-plum-50/60"
            >
              <span>
                {response.mode === "insufficient_evidence" ? "Possibly related reading" : "Sources"} ({response.sources.length})
              </span>
              <ChevronDown className={cn("size-4 transition-transform", showSources && "rotate-180")} aria-hidden />
            </button>
            {showSources && (
              <ul className="space-y-2 px-5 pb-5">
                {response.sources.map((s) => (
                  <SourceItem key={`${s.source_id}-${s.ref}`} source={s} highlighted={highlight === s.ref} />
                ))}
              </ul>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
