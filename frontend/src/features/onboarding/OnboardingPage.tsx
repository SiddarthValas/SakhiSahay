import { useMemo, useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { addDays, format, parseISO } from "date-fns";
import { ArrowLeft, Check, Minus, Plus } from "lucide-react";
import { Mark } from "@/components/layout/AppShell";
import { GhostMark } from "@/components/privacy/Ghost";
import { useAuth } from "@/features/auth/AuthContext";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";
import { usePrivacy } from "@/lib/privacy";
import { loadProfile, markOnboarded, saveProfile, type Goal, type Profile } from "@/lib/profile";
import type { LanguageChoice, LifeStage } from "@/lib/types";

type Step = "start" | "name" | "goals" | "language" | "stage" | "period" | "length" | "phone" | "done";
const QUESTIONS: Step[] = ["name", "goals", "language", "stage", "period", "length", "phone"];

const GOALS: { key: Goal; label: string }[] = [
  { key: "track", label: "Know when my period is coming" },
  { key: "ask", label: "Ask health questions privately" },
  { key: "pcos", label: "Check for signs of PCOS" },
  { key: "doctor", label: "Talk to a doctor" },
];

const LANGUAGES: { key: LanguageChoice; label: string; hint: string; lang?: string }[] = [
  { key: "en", label: "English", hint: "Answers in English" },
  { key: "hi", label: "हिन्दी", hint: "उत्तर हिन्दी में", lang: "hi" },
  { key: "hinglish", label: "Hinglish", hint: "Jawab Hinglish mein" },
  { key: "auto", label: "Whatever I type in", hint: "Reply in the language of each question" },
];

const STAGES: { key: LifeStage | "skip"; label: string }[] = [
  { key: "not_pregnant", label: "No" },
  { key: "pregnant", label: "Yes, I am pregnant" },
  { key: "postpartum", label: "I had a baby in the last 6 weeks" },
  { key: "skip", label: "Prefer not to say" },
];

function Option({ selected, onClick, children, multi = false }: { selected: boolean; onClick: () => void; children: ReactNode; multi?: boolean }) {
  return (
    <button
      type="button"
      role={multi ? "checkbox" : "radio"}
      aria-checked={selected}
      onClick={onClick}
      className={cn(
        "flex w-full items-center gap-4 rounded-2xl px-5 py-4 text-left text-base font-medium ring-1 transition-all duration-200",
        selected ? "bg-[#fff7fb] text-[#2a1724] ring-white" : "bg-white/[0.06] text-white ring-white/15 hover:bg-white/[0.1]",
      )}
    >
      <span className="flex-1">{children}</span>
      <span
        aria-hidden
        className={cn(
          "flex size-6 shrink-0 items-center justify-center border-2 transition-colors",
          multi ? "rounded-lg" : "rounded-full",
          selected ? "border-[#d4317a] bg-[#d4317a] text-white" : "border-white/30",
        )}
      >
        {selected && <Check className="size-4" strokeWidth={3} />}
      </span>
    </button>
  );
}

/** Flo-style setup: one question per screen, every question can be skipped, nothing is required. */
export function OnboardingPage() {
  const navigate = useNavigate();
  const { authenticated, session } = useAuth();
  const { setAnonymous, setDiscreet, anonymous } = usePrivacy();
  const initial = useMemo(loadProfile, []);
  const prefilledName = initial.name ?? (authenticated && session.display_name && session.display_name !== "Friend" ? session.display_name : "");
  const [step, setStep] = useState<Step>(() => (authenticated ? (prefilledName ? "goals" : "name") : "start"));
  const [dir, setDir] = useState(1);
  const [name, setName] = useState(prefilledName);
  const [goals, setGoals] = useState<Goal[]>(initial.goals ?? []);
  const [language, setLanguage] = useState<LanguageChoice | null>(initial.language ?? null);
  const [stage, setStage] = useState<LifeStage | "skip" | null>(initial.lifeStage === undefined ? null : initial.lifeStage ?? "skip");
  const [lastStart, setLastStart] = useState("");
  const [days, setDays] = useState(5);
  const [shared, setShared] = useState<boolean | null>(null);
  const [saving, setSaving] = useState(false);
  const [saveNote, setSaveNote] = useState<string | null>(null);

  const today = format(new Date(), "yyyy-MM-dd");
  const qIndex = QUESTIONS.indexOf(step);

  const go = (to: Step, d = 1) => {
    setDir(d);
    setStep(to);
  };
  const next = () => {
    if (step === "period" && !lastStart) return go("phone"); // no date: period length means nothing
    const i = QUESTIONS.indexOf(step);
    if (i === QUESTIONS.length - 1) return finish();
    go(QUESTIONS[i + 1]);
  };
  const back = () => {
    if (step === "phone" && !lastStart) return go("period", -1);
    const i = QUESTIONS.indexOf(step);
    go(i <= 0 ? "start" : QUESTIONS[i - 1], -1);
  };

  const leave = (to = "/") => {
    markOnboarded();
    navigate(to, { replace: true });
  };

  async function finish(sharedAnswer: boolean | null = shared) {
    const profile: Profile = {
      name: name.trim().slice(0, 40) || undefined,
      goals,
      language: language ?? undefined,
      lifeStage: stage === null ? undefined : stage === "skip" ? null : stage,
    };
    saveProfile(profile);
    markOnboarded();
    if (sharedAnswer !== null) setDiscreet(sharedAnswer);
    setShared(sharedAnswer);
    setSaveNote(null);
    if (lastStart) {
      setSaving(true);
      const end = format(addDays(parseISO(lastStart), days - 1), "yyyy-MM-dd");
      try {
        await api.createPeriod({ start_date: lastStart, end_date: end < today ? end : null });
        setSaveNote(`Saved your period from ${format(parseISO(lastStart), "d MMM")}. Your cycle ring is ready on the home screen.`);
      } catch (e) {
        setSaveNote(`Your period could not be saved (${e instanceof ApiError ? e.message : "the server did not answer"}). You can add it in the tracker.`);
      } finally {
        setSaving(false);
      }
    }
    go("done");
  }

  const canContinue =
    (step === "name" && name.trim().length > 0) ||
    (step === "goals" && goals.length > 0) ||
    (step === "language" && language !== null) ||
    (step === "stage" && stage !== null) ||
    (step === "period" && !!lastStart && lastStart <= today) ||
    step === "length" ||
    (step === "phone" && shared !== null);

  const toggleGoal = (g: Goal) => setGoals((gs) => (gs.includes(g) ? gs.filter((x) => x !== g) : [...gs, g]));

  let title: ReactNode = null;
  let hint: ReactNode = null;
  let body: ReactNode = null;
  switch (step) {
    case "name":
      title = "What should we call you?";
      hint = "Used only to greet you. It stays on this phone.";
      body = (
        <input
          autoFocus
          value={name}
          maxLength={40}
          onChange={(e) => setName(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && canContinue && next()}
          placeholder="Your name or a nickname"
          className="h-14 w-full rounded-2xl bg-white/[0.07] px-5 text-lg text-white ring-1 ring-white/20 placeholder:text-white/40 focus:outline-none focus:ring-2 focus:ring-[#f09bbd]"
        />
      );
      break;
    case "goals":
      title = "What would you like help with?";
      hint = "Pick as many as you like. Your home screen puts these first.";
      body = (
        <div className="grid gap-2.5" role="group">
          {GOALS.map((g) => (
            <Option key={g.key} multi selected={goals.includes(g.key)} onClick={() => toggleGoal(g.key)}>
              {g.label}
            </Option>
          ))}
        </div>
      );
      break;
    case "language":
      title = "Which language feels easiest?";
      hint = "The Assistant and the check results start in this language. You can switch any time.";
      body = (
        <div className="grid gap-2.5" role="radiogroup">
          {LANGUAGES.map((l) => (
            <Option key={l.key} selected={language === l.key} onClick={() => setLanguage(l.key)}>
              <span lang={l.lang}>{l.label}</span>
              <span className="block text-sm font-normal opacity-70">{l.hint}</span>
            </Option>
          ))}
        </div>
      );
      break;
    case "stage":
      title = "Are you pregnant, or did you have a baby recently?";
      hint = "Some warning signs matter more in pregnancy and after birth, so the Assistant watches for them.";
      body = (
        <div className="grid gap-2.5" role="radiogroup">
          {STAGES.map((s) => (
            <Option key={s.key} selected={stage === s.key} onClick={() => setStage(s.key)}>
              {s.label}
            </Option>
          ))}
        </div>
      );
      break;
    case "period":
      title = "When did your last period start?";
      hint = "A rough date is fine. This starts your cycle ring and the first prediction.";
      body = (
        <input
          type="date"
          max={today}
          value={lastStart}
          onChange={(e) => setLastStart(e.target.value)}
          className="h-14 w-full rounded-2xl bg-white/[0.07] px-5 text-lg text-white ring-1 ring-white/20 [color-scheme:dark] focus:outline-none focus:ring-2 focus:ring-[#f09bbd]"
        />
      );
      break;
    case "length":
      title = "How many days does it usually last?";
      hint = "Most periods last 3 to 7 days.";
      body = (
        <div className="flex items-center justify-center gap-8">
          <button type="button" aria-label="Fewer days" onClick={() => setDays((d) => Math.max(1, d - 1))} className="flex size-14 items-center justify-center rounded-full bg-white/[0.08] ring-1 ring-white/20 hover:bg-white/[0.14]">
            <Minus className="size-6" aria-hidden />
          </button>
          <p className="w-32 text-center" aria-live="polite">
            <span className="block font-display text-7xl font-semibold tracking-[-0.04em]">{days}</span>
            <span className="text-base text-white/70">{days === 1 ? "day" : "days"}</span>
          </p>
          <button type="button" aria-label="More days" onClick={() => setDays((d) => Math.min(12, d + 1))} className="flex size-14 items-center justify-center rounded-full bg-white/[0.08] ring-1 ring-white/20 hover:bg-white/[0.14]">
            <Plus className="size-6" aria-hidden />
          </button>
        </div>
      );
      break;
    case "phone":
      title = "Does anyone else use this phone?";
      hint = "Discreet mode renames the app to Notes, shows a plain notes screen until you tap Open, and adds a quick exit. It is a disguise, not a lock: set a PIN in Privacy for real protection.";
      body = (
        <div className="grid gap-2.5" role="radiogroup">
          <Option selected={shared === true} onClick={() => setShared(true)}>
            Yes, keep it discreet
          </Option>
          <Option selected={shared === false} onClick={() => setShared(false)}>
            No, it is just mine
          </Option>
        </div>
      );
      break;
  }

  return (
    <div className="grain relative flex min-h-dvh flex-col overflow-hidden bg-[#1a0a16] text-white">
      <div className="pointer-events-none absolute -right-40 -top-40 -z-10 size-[36rem] rounded-full bg-[#d4317a] opacity-25 blur-[130px]" aria-hidden />
      <div className="pointer-events-none absolute -bottom-48 -left-32 -z-10 size-[30rem] rounded-full bg-[#e8a33d] opacity-[0.12] blur-[130px]" aria-hidden />

      <header className="flex items-center gap-4 px-5 pt-5 sm:px-10 sm:pt-7">
        {qIndex >= 0 ? (
          <button type="button" onClick={back} aria-label="Back" className="flex size-10 items-center justify-center rounded-full hover:bg-white/10">
            <ArrowLeft className="size-5" aria-hidden />
          </button>
        ) : (
          <Link to="/welcome" className="flex items-center gap-2.5" aria-label="Back to the welcome page">
            <Mark className="size-8 text-white" />
            <span className="font-display text-lg font-semibold">SakhiSahay</span>
          </Link>
        )}
        {qIndex >= 0 && (
          <div className="flex flex-1 gap-1.5" role="progressbar" aria-valuemin={1} aria-valuemax={QUESTIONS.length} aria-valuenow={qIndex + 1} aria-label="Setup progress">
            {QUESTIONS.map((q, i) => (
              <span key={q} className="h-1 flex-1 overflow-hidden rounded-full bg-white/15">
                <span className="block h-full rounded-full bg-[#f06aa5] transition-[width] duration-500" style={{ width: i <= qIndex ? "100%" : "0%" }} />
              </span>
            ))}
          </div>
        )}
        {qIndex >= 0 ? (
          <button type="button" onClick={() => leave()} className="text-sm font-medium text-white/70 hover:text-white">
            Skip setup
          </button>
        ) : (
          <span className="flex-1" />
        )}
      </header>

      <main className="mx-auto flex w-full max-w-xl flex-1 flex-col px-5 pb-8 pt-10 sm:pt-16">
        <div key={step} className={cn("flex flex-1 flex-col motion-safe:animate-[ss-step_420ms_cubic-bezier(.22,1,.36,1)]", dir < 0 && "[--ss-from:-28px]")}>
          {step === "start" && (
            <>
              <h1 className="font-display text-4xl font-semibold leading-[1.05] tracking-[-0.03em] sm:text-5xl">How would you like to start?</h1>
              <p className="mt-4 text-lg leading-relaxed text-[#ecd3e1]">You can change any of this later in Privacy.</p>
              <div className="mt-10 grid gap-3">
                <button type="button" onClick={() => go("name")} className="group rounded-3xl bg-[#fff7fb] p-6 text-left text-[#2a1724] transition-transform hover:-translate-y-0.5">
                  <span className="block font-display text-2xl font-semibold tracking-[-0.02em]">Set it up for me</span>
                  <span className="mt-1 block text-base text-[#6b5563]">Seven quick questions, about a minute. Skip any of them.</span>
                </button>
                <button type="button" onClick={() => leave()} className="rounded-3xl bg-white/[0.06] p-6 text-left ring-1 ring-white/15 transition-colors hover:bg-white/[0.1]">
                  <span className="block font-display text-2xl font-semibold tracking-[-0.02em]">Skip for now</span>
                  <span className="mt-1 block text-base text-white/70">Go straight in and add things as you go.</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setAnonymous(true);
                    leave();
                  }}
                  className="flex items-center gap-4 rounded-3xl bg-white/[0.06] p-6 text-left ring-1 ring-white/15 transition-colors hover:bg-white/[0.1]"
                >
                  <GhostMark className="size-12 shrink-0 text-white" />
                  <span>
                    <span className="block font-display text-2xl font-semibold tracking-[-0.02em]">Use anonymously</span>
                    <span className="mt-1 block text-base text-white/70">Nothing about you is read or saved. Ends when you close the tab.</span>
                  </span>
                </button>
              </div>
            </>
          )}

          {qIndex >= 0 && (
            <>
              <h1 className="font-display text-[2.1rem] font-semibold leading-[1.08] tracking-[-0.03em] sm:text-5xl">{title}</h1>
              <p className="mt-4 text-base leading-relaxed text-[#ecd3e1] sm:text-lg">{hint}</p>
              <div className="mt-9">{body}</div>
              <div className="mt-auto flex flex-col gap-2 pt-10">
                <button
                  type="button"
                  disabled={!canContinue || saving}
                  onClick={next}
                  className="h-14 rounded-full bg-[#d4317a] text-base font-semibold text-white shadow-[0_14px_40px_-14px_rgba(212,49,122,0.95)] transition-colors hover:bg-[#b8246a] disabled:bg-white/10 disabled:text-white/40 disabled:shadow-none"
                >
                  {saving ? "Saving..." : step === "phone" ? "Finish" : "Continue"}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    if (step === "period") setLastStart("");
                    if (step === "phone") {
                      return finish(null);
                    }
                    if (step === "period") return go("phone");
                    next();
                  }}
                  className="h-12 rounded-full text-base font-medium text-white/70 hover:text-white"
                >
                  {step === "period" ? "I don't remember" : "Skip this question"}
                </button>
              </div>
            </>
          )}

          {step === "done" && (
            <div className="flex flex-1 flex-col items-center justify-center text-center">
              <span className="flex size-20 items-center justify-center rounded-full bg-[#d4317a] shadow-[0_20px_60px_-15px_rgba(212,49,122,0.9)]">
                <Check className="size-10" strokeWidth={2.5} aria-hidden />
              </span>
              <h1 className="mt-8 font-display text-4xl font-semibold tracking-[-0.03em] sm:text-5xl">
                {name.trim() ? `You're all set, ${name.trim()}.` : "You're all set."}
              </h1>
              {saveNote && <p className="mt-4 max-w-[40ch] text-lg leading-relaxed text-[#ecd3e1]">{saveNote}</p>}
              {shared && <p className="mt-3 max-w-[40ch] text-base text-white/70">Discreet mode is on. Add a PIN in Privacy if you like.</p>}
              <button type="button" onClick={() => leave()} className="mt-10 h-14 rounded-full bg-[#fff7fb] px-8 text-base font-semibold text-[#2a1724] hover:bg-white/90">
                Open SakhiSahay
              </button>
            </div>
          )}
        </div>
      </main>
      {anonymous && <span className="sr-only">Anonymous mode is on</span>}
    </div>
  );
}
