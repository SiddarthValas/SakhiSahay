import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { BookOpenText, CalendarHeart, ClipboardCheck, Droplets, MessageCircleHeart, Pill, Sparkles, Stethoscope } from "lucide-react";
import { useAuth } from "@/features/auth/AuthContext";
import { LoginRequiredCard } from "@/features/auth/AuthPages";
import { Badge } from "@/components/ui/Badge";
import { Card, CardHeader } from "@/components/ui/Card";
import { EmptyState, Skeleton } from "@/components/ui/EmptyState";
import { api } from "@/lib/api";
import { usePrivacy } from "@/lib/privacy";
import { differenceInCalendarDays, parseISO } from "date-fns";
import { fmtDate, fmtRange, greeting } from "@/lib/dates";
import type { InsightsResponse } from "@/lib/types";
import { CycleBangle } from "./CycleBangle";
import { InstallCard } from "@/components/install/InstallCard";
import { AnonymousNotice } from "@/components/privacy/Ghost";
import { loadProfile, type Goal } from "@/lib/profile";
import { ComplicationAlerts } from "../tracker/ComplicationAlerts";
import { CycleCalendar } from "../tracker/CycleCalendar";
import { InsightCard } from "../tracker/InsightCards";
import { TrendCharts } from "../tracker/TrendCharts";
import { VISIT_NOTE_CHAT } from "../assistant/visitNote";

const QUICK_QUESTIONS = ["What is a normal cycle length?", "PCOS ke symptoms kya hote hain?", "माहवारी में दर्द क्यों होता है?"];

function QuickAction({ to, icon: Icon, title, text }: { to: string; icon: typeof Droplets; title: string; text: string }) {
  return (
    <Link to={to} className="spotlight group flex items-center gap-4 rounded-2xl border border-ivory-300 bg-white p-4 transition-colors hover:border-plum-300">
      <span className="flex size-11 shrink-0 items-center justify-center rounded-2xl bg-plum-100 text-plum-700 transition-colors group-hover:bg-plum-700 group-hover:text-white">
        <Icon className="size-5" aria-hidden />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block text-sm font-semibold text-ink-900">{title}</span>
        <span className="block text-xs text-ink-500">{text}</span>
      </span>
    </Link>
  );
}

type Phase = "none" | "period" | "between" | "expected";

/** Hero glow per cycle phase: rani in her period, haldi when the next one is near, a cool violet in between. */
const GLOW: Record<Phase, [string, string]> = {
  none: ["#d4317a", "#e8a33d"],
  period: ["#e0307e", "#ff7aa8"],
  between: ["#7b5cd6", "#d4317a"],
  expected: ["#e0307e", "#e8a33d"],
};

const ACTIONS: Record<Goal | "symptom", { to: string; icon: typeof Droplets; title: string; text: string }> = {
  track: { to: "/tracker", icon: Droplets, title: "Log a period", text: "Start or end date, flow optional" },
  symptom: { to: "/tracker", icon: CalendarHeart, title: "Log a symptom", text: "Cramps, fatigue, mood and more" },
  ask: { to: "/assistant", icon: MessageCircleHeart, title: "Ask a question", text: "Answers with real citations" },
  pcos: { to: "/checks", icon: ClipboardCheck, title: "PCOS self-check", text: "Two minutes, tells you if a test is worth it" },
  doctor: { to: "/doctors", icon: Stethoscope, title: "Talk to a doctor", text: "eSanjeevani, Practo or nearby" },
};

/** Three shortcuts: the goals she picked at setup first, then the everyday defaults. */
function quickActions(goals: Goal[] = []) {
  const order: (Goal | "symptom")[] = [...goals, "track", "symptom", "ask"];
  return [...new Set(order)].slice(0, 3).map((k) => ACTIONS[k]);
}

function bangleData(data: InsightsResponse | undefined) {
  const stats = data?.stats;
  const p = data?.prediction ?? null;
  const day = stats?.days_since_last_period_start != null ? stats.days_since_last_period_start + 1 : null;
  const cycleLength = Math.round(p?.expected_cycle_length ?? stats?.median_cycle_length ?? 28);
  const periodDays = Math.max(1, Math.round(stats?.average_period_duration ?? 5));
  const last = stats?.last_period_start ? parseISO(stats.last_period_start) : null;
  const offset = (iso: string) => (last ? differenceInCalendarDays(parseISO(iso), last) : null);
  let headline = "See your cycle at a glance";
  let detail = "Log the first day of your last period. Your cycle appears here as a ring, and SakhiSahay starts learning your own rhythm.";
  if (p && day !== null) {
    const used = p.method === "ovulation" ? "updated from your positive ovulation test"
      : p.cycles_used ? `from ${p.cycles_used} of your cycles` : "from typical cycles until you log more";
    // A date that has already passed is never shown as the forecast (external audit, December).
    const passed = p.status !== "period_now" && p.days_until < 0;
    detail = passed
      ? "Later than almost every cycle in the data, so there is no reliable date to show. Late periods are common; if you could be pregnant, a test is a sensible next step, and if periods stay irregular, mention it to a doctor."
      : `${p.method === "late_update" ? "Now most likely" : "Most likely"} ${fmtDate(p.predicted_start, "d MMM")}, range ${fmtDate(p.window_start, "d MMM")} to ${fmtDate(p.window_end, "d MMM")}, ${used}.`;
    headline =
      p.status === "period_now" ? `Period day ${day}`
      : p.status === "due" ? "Your period could start any day now"
      : p.status === "later_than_usual" ? "Your period is later than your usual range"
      : `Next period in about ${p.days_until} day${p.days_until === 1 ? "" : "s"}`;
  }
  const ws = p ? offset(p.window_start) : null;
  const phase: Phase =
    day === null ? "none"
    : p?.status === "period_now" || day <= periodDays ? "period"
    : p?.status === "due" || p?.status === "later_than_usual" || (ws !== null && day >= ws) ? "expected"
    : "between";
  return {
    day,
    phase,
    cycleLength,
    periodDays,
    windowStart: p ? offset(p.window_start) : null,
    windowEnd: p ? offset(p.window_end) : null,
    headline,
    detail,
  };
}

function RecordsHome() {
  const periods = useQuery({ queryKey: ["tracker", "periods"], queryFn: api.periods });
  const symptoms = useQuery({ queryKey: ["tracker", "symptoms"], queryFn: api.symptoms });
  const insights = useQuery({ queryKey: ["insights"], queryFn: api.insights });
  const { discreet } = usePrivacy().settings;
  const due = useQuery({ queryKey: ["notifications", "due", discreet], queryFn: () => api.dueNotifications(discreet) });
  const profile = loadProfile();
  const hello = profile.name && !discreet ? `${greeting()}, ${profile.name}` : greeting();
  const bangle = bangleData(insights.data);

  const loading = periods.isLoading || insights.isLoading;
  const hasRecords = (periods.data?.length ?? 0) + (symptoms.data?.length ?? 0) > 0;
  const stats = insights.data?.stats;
  const latest = periods.data?.[0];
  const highlight = insights.data?.insights.find((i) => i.kind !== "guidance") ?? insights.data?.insights[0];
  const recent = [
    ...(periods.data ?? []).slice(0, 3).map((p) => ({ id: p.id, date: p.start_date, label: `Period ${fmtRange(p.start_date, p.end_date)}`, kind: "period" as const })),
    ...(symptoms.data ?? []).slice(0, 3).map((s) => ({ id: s.id, date: s.record_date, label: `${s.symptom.replace("_", " ")} logged`, kind: "symptom" as const })),
  ]
    .sort((a, b) => (a.date < b.date ? 1 : -1))
    .slice(0, 4);

  return (
    <div className="space-y-8">
      <InstallCard />
      {discreet ? (
        <section className="rounded-3xl border border-ivory-300 bg-white px-6 py-8 sm:px-10">
          <p className="text-sm font-medium text-ink-500">{greeting()}</p>
          <h1 className="mt-1 font-sans text-3xl font-semibold text-ink-900">Notes</h1>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link to="/assistant" className="inline-flex h-11 items-center gap-2 rounded-2xl bg-ink-900 px-5 text-sm font-medium text-white">
              <MessageCircleHeart className="size-5" aria-hidden /> Ask
            </Link>
            <Link to="/tracker" className="inline-flex h-11 items-center gap-2 rounded-2xl border border-ivory-300 px-5 text-sm font-medium text-ink-900">
              <CalendarHeart className="size-5" aria-hidden /> Add entry
            </Link>
          </div>
        </section>
      ) : (
      <section className="grain relative overflow-hidden rounded-[2rem] bg-plum-800 px-5 py-7 text-white shadow-lift sm:px-10 sm:py-10">
        <div className="pointer-events-none absolute -right-24 -top-28 -z-10 size-[28rem] rounded-full opacity-35 blur-3xl transition-colors duration-[1500ms]" style={{ backgroundColor: GLOW[bangle.phase][0] }} aria-hidden />
        <div className="pointer-events-none absolute -bottom-40 left-0 -z-10 size-96 rounded-full opacity-20 blur-3xl transition-colors duration-[1500ms]" style={{ backgroundColor: GLOW[bangle.phase][1] }} aria-hidden />
        <div className="grid items-center gap-8 md:grid-cols-[auto_1fr] md:gap-12">
          <div className="mx-auto w-[190px] sm:w-[240px] md:mx-0 md:w-[260px]">
            <CycleBangle
              day={bangle.day}
              cycleLength={bangle.cycleLength}
              periodDays={bangle.periodDays}
              windowStart={bangle.windowStart}
              windowEnd={bangle.windowEnd}
              particles
            />
          </div>
          <div className="max-w-xl">
            <p className="hidden text-base text-plum-200 sm:block">{hello}</p>
            <h1 className="mt-2 text-[1.9rem] font-semibold leading-[1.08] sm:text-[2.9rem]">{bangle.headline}</h1>
            <p className="mt-3 max-w-[52ch] text-base leading-relaxed text-plum-100/90">{bangle.detail}</p>
            {bangle.day !== null && (
              <ul className="mt-5 flex flex-wrap gap-x-5 gap-y-2 text-sm text-plum-100" aria-label="Ring legend">
                <li className="flex items-center gap-2"><span className="size-2.5 rounded-full bg-rose-500" aria-hidden />Period days</li>
                <li className="flex items-center gap-2"><span className="size-2.5 rounded-full bg-haldi-400" aria-hidden />When your next period is likely</li>
                <li className="flex items-center gap-2"><span className="size-2.5 rounded-full border-2 border-rose-500 bg-white" aria-hidden />Today</li>
              </ul>
            )}
            <div className="mt-7 flex flex-wrap gap-3">
              <Link to="/tracker" className="inline-flex h-12 items-center gap-2 rounded-2xl bg-rose-500 px-5 text-base font-semibold text-white shadow-[0_10px_30px_-12px_rgba(212,49,122,0.9)] transition-colors hover:bg-rose-700">
                <CalendarHeart className="size-5" aria-hidden /> {hasRecords ? "Log today" : "Log my last period"}
              </Link>
              <Link to={VISIT_NOTE_CHAT} className="inline-flex min-h-12 items-center gap-2 rounded-2xl bg-white/10 px-5 py-2 text-base font-medium text-white ring-1 ring-white/20 transition-colors hover:bg-white/15">
                <MessageCircleHeart className="size-5 shrink-0" aria-hidden /> Something changed with my period
              </Link>
            </div>
          </div>
        </div>
      </section>
      )}

      {!discreet && !!insights.data?.alerts?.length && <ComplicationAlerts alerts={insights.data.alerts} compact />}

      {!discreet && due.data?.notifications.some((n) => n.kind === "ovulation_window") && (
        <div className="rounded-2xl border border-sage-200 bg-sage-50 px-4 py-3 text-sm text-sage-900">
          {due.data.notifications
            .filter((n) => n.kind === "ovulation_window")
            .map((n) => (
              <div key={n.id} className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="font-semibold">{n.title}</p>
                  <p className="text-xs text-sage-800">{n.body}</p>
                </div>
                <Link to={n.action_url} className="rounded-xl bg-sage-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-sage-800">
                  {n.action_label}
                </Link>
              </div>
            ))}
        </div>
      )}

      <section aria-labelledby="quick-actions">
        <h2 id="quick-actions" className="sr-only">
          Quick actions
        </h2>
        <div className="grid gap-3 sm:grid-cols-3">
          {quickActions(profile.goals).map((a) => (
            <QuickAction key={a.title} {...a} />
          ))}
        </div>
      </section>

      <div className="grid gap-6 lg:grid-cols-[1fr_1fr]">
        <Card>
          <CardHeader title={hasRecords ? "Your calendar" : "Start your history"} action={<Link to="/tracker" className="text-sm font-medium text-plum-700 hover:underline">Open tracker</Link>} />
          {loading ? (
            <Skeleton className="h-40" />
          ) : !hasRecords ? (
            <EmptyState
              icon={<Droplets className="size-5" aria-hidden />}
              title="No records yet"
              description="Log your most recent period to begin. After three logged periods SakhiSahay can describe your cycle lengths - from your own data only."
              action={
                <Link to="/tracker" className="inline-flex h-9 items-center rounded-xl border border-plum-200 bg-white px-3.5 text-sm font-medium text-plum-800 hover:bg-plum-50">
                  Log my first period
                </Link>
              }
            />
          ) : (
            <div className="space-y-4">
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-2xl bg-ivory-100 p-3">
                  <p className="text-xs font-semibold text-ink-400">Last period</p>
                  <p className="text-sm font-semibold text-ink-900">{latest ? fmtDate(latest.start_date, "d MMM") : "-"}</p>
                  <p className="text-xs text-ink-500">{latest?.end_date ? `${fmtDate(latest.end_date, "d MMM")} end` : latest ? "ongoing" : ""}</p>
                </div>
                <div className="rounded-2xl bg-ivory-100 p-3">
                  <p className="text-xs font-semibold text-ink-400">Median cycle</p>
                  <p className="text-sm font-semibold text-ink-900">{stats?.median_cycle_length ? `${stats.median_cycle_length} days` : "needs 3 periods"}</p>
                  <p className="text-xs text-ink-500">{stats?.completed_cycles ? `${stats.completed_cycles} cycles logged` : ""}</p>
                </div>
              </div>
              <CycleCalendar
                periods={periods.data ?? []}
                symptoms={symptoms.data ?? []}
                fertileWindow={insights.data?.fertile_window}
                planningPregnancy={insights.data?.planning_pregnancy ?? false}
                compact
              />
            </div>
          )}
        </Card>

        <div className="space-y-6">
          <Card>
            <CardHeader title="From your records" />
            {loading ? (
              <Skeleton className="h-24" />
            ) : highlight ? (
              <InsightCard insight={highlight} compact />
            ) : (
              <div className="rounded-2xl border border-dashed border-plum-200 bg-plum-50/40 p-4 text-sm text-ink-500">
                <Sparkles className="mb-2 size-4 text-plum-500" aria-hidden />
                {insights.data?.requirements[0]?.message ?? "Insights appear once your records can support them."}
              </div>
            )}
          </Card>

          <Card>
            <CardHeader title="Latest entries" />
            {recent.length === 0 ? (
              <p className="text-sm text-ink-500">Nothing logged yet.</p>
            ) : (
              <ul className="divide-y divide-ivory-200 text-sm">
                {recent.map((r) => (
                  <li key={`${r.kind}-${r.id}`} className="flex items-center gap-3 py-2">
                    <span className={`size-2 rounded-full ${r.kind === "period" ? "bg-plum-600" : "bg-rose-500"}`} aria-hidden />
                    <span className="flex-1 text-ink-900">{r.label.charAt(0).toUpperCase() + r.label.slice(1)}</span>
                    <span className="text-xs text-ink-400">{fmtDate(r.date, "d MMM")}</span>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      </div>

      {!discreet && <TrendCharts cycleTrend={insights.data?.cycle_trend ?? []} symptomTrend={insights.data?.symptom_trend ?? []} />}

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader title="Try the assistant" description="Three suggested questions in three languages." />
          <div className="flex flex-wrap gap-2">
            {QUICK_QUESTIONS.map((q) => (
              <Link key={q} to={`/assistant?q=${encodeURIComponent(q)}`} className="rounded-full border border-ivory-300 bg-white px-4 py-2 text-sm text-ink-700 shadow-soft hover:border-plum-300 hover:text-plum-800">
                {q}
              </Link>
            ))}
          </div>
          <p className="mt-4 flex items-center gap-2 text-xs text-ink-500">
            <BookOpenText className="size-4" aria-hidden /> Every answer lists the exact passages it used.{" "}
            <Link to="/sources" className="font-medium text-plum-700 hover:underline">
              See all sources
            </Link>
          </p>
        </Card>
        <Card className="bg-lavender-100/50">
          <CardHeader title="Doctor Connect" description="Make a one-page summary of your records, then talk to a doctor through eSanjeevani (free), Practo or a clinic near you." />
          <Badge tone="sage">Free option: eSanjeevani</Badge>
          <Link to="/doctors" className="mt-4 flex items-center gap-2 text-sm font-medium text-plum-700 hover:underline">
            <Stethoscope className="size-4" aria-hidden /> Prepare a visit summary
          </Link>
        </Card>
      </div>
    </div>
  );
}

export function DashboardPage() {
  const { anonymous } = usePrivacy();
  const { authenticated } = useAuth();
  if (authenticated && !anonymous) return <RecordsHome />;
  return (
    <div className="space-y-8">
      {authenticated ? (
        <AnonymousNotice
          title="You are anonymous"
          text="Your cycle ring, calendar and entries stay hidden, and nothing you do here is added to your records. Ask anything, try the PCOS self-check, check medicines, or find a doctor."
        />
      ) : (
        <LoginRequiredCard
          title="Welcome to SakhiSahay"
          description="You are browsing anonymously. Log in or sign up to track periods, view your cycle ring, and save records privately—or continue using public features below."
        />
      )}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <QuickAction to={VISIT_NOTE_CHAT} icon={MessageCircleHeart} title="Ask anonymously" text="Cited answers in English, Hindi & Hinglish" />
        <QuickAction to="/checks" icon={ClipboardCheck} title="PCOS self-check" text="11 plain questions, result not saved" />
        <QuickAction to="/medicines" icon={Pill} title="Medicines & Re 1 pads" text="Check Jan Aushadhi generics & Kendras" />
        <QuickAction to="/doctors" icon={Stethoscope} title="Find a doctor" text="eSanjeevani, Practo or a clinic near you" />
      </div>
    </div>
  );
}
