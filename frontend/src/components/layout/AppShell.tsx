import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { BookOpenText, CalendarHeart, ClipboardCheck, House, Info, LogOut, MessageCircleHeart, NotebookPen, Shield, Stethoscope } from "lucide-react";
import { api } from "@/lib/api";
import { cn } from "@/lib/cn";
import { DISCREET_LABELS, usePrivacy } from "@/lib/privacy";
import { useSpotlight } from "@/lib/useSpotlight";
import { ThemeButton, ThemeToggle } from "./ThemeToggle";
import { useOnline } from "@/lib/install";
import { WifiOff } from "lucide-react";
import { AnonymousButton, AnonymousSwitch, GhostMark } from "@/components/privacy/Ghost";

const nav = [
  { to: "/", label: "Home", icon: House, end: true },
  { to: "/assistant", label: "Assistant", icon: MessageCircleHeart },
  { to: "/tracker", label: "Tracker", icon: CalendarHeart },
  { to: "/checks", label: "Checks", icon: ClipboardCheck },
  { to: "/doctors", label: "Doctor Connect", icon: Stethoscope },
  { to: "/sources", label: "Sources", icon: BookOpenText },
];

/** The mark: an open ring with one bright bead - the cycle, worn like a bangle. */
export function Mark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 40 40" className={className} aria-hidden>
      <circle cx="20" cy="20" r="13" fill="none" stroke="currentColor" strokeWidth="4" strokeLinecap="round" strokeDasharray="62 20" transform="rotate(-70 20 20)" />
      <circle cx="31.5" cy="11" r="3.6" fill="#d4317a" />
    </svg>
  );
}

function Brand({ tone }: { tone: "dark" | "light" }) {
  const { settings, anonymous } = usePrivacy();
  const dark = tone === "dark";
  if (settings.discreet) {
    return (
      <div className="flex items-center gap-3">
        <span className={cn("flex size-10 items-center justify-center rounded-2xl", dark ? "bg-white/10 text-white" : "bg-ivory-200 text-ink-700")}>
          <NotebookPen className="size-5" aria-hidden />
        </span>
        <p className={cn("font-display text-xl font-semibold", dark ? "text-white" : "text-ink-900")}>Notes</p>
      </div>
    );
  }
  return (
    <div className="flex items-center gap-2.5">
      {anonymous ? (
        <GhostMark className={cn("size-9", dark ? "text-white" : "text-plum-300")} />
      ) : (
        <Mark className={cn("size-9", dark ? "text-plum-200" : "text-plum-700")} />
      )}
      <div className="leading-none">
        <p className={cn("font-display text-[1.35rem] font-semibold tracking-tight", dark ? "text-white" : "text-plum-800")}>SakhiSahay</p>
        {anonymous ? (
          <p className={cn("mt-1 text-xs", dark ? "text-plum-200" : "text-ink-500")}>Anonymous</p>
        ) : (
          <p className={cn("mt-1 text-xs", dark ? "text-plum-200" : "text-ink-500")} lang="hi">सखी सहाय</p>
        )}
      </div>
    </div>
  );
}

function QuickExit({ compact = false }: { compact?: boolean }) {
  const { settings, quickExit } = usePrivacy();
  if (!settings.discreet) return null;
  return (
    <button
      type="button"
      onClick={quickExit}
      title="Leave quickly (or press Esc three times)"
      className={cn(
        "inline-flex items-center gap-1.5 rounded-xl font-medium",
        compact ? "h-9 border border-ivory-300 bg-white px-3 text-xs text-ink-700" : "h-10 w-full justify-center bg-white/10 px-3 text-sm text-white hover:bg-white/15",
      )}
    >
      <LogOut className="size-4" aria-hidden /> Exit
    </button>
  );
}

function StatusPill() {
  const { data } = useQuery({ queryKey: ["health"], queryFn: api.health, refetchInterval: 30_000, retry: 1 });
  if (!data) return <p className="text-xs text-plum-200">Connecting...</p>;
  const live = data.llm.configured && data.knowledge.index_ready;
  return (
    <div className="space-y-0.5 text-xs text-plum-200">
      <p className="flex items-center gap-2">
        <span className={cn("size-2 rounded-full", live ? "bg-sage-500" : "bg-haldi-400")} aria-hidden />
        {live ? `Assistant live (${data.llm.model})` : data.knowledge.index_ready ? "Answers from sources only (no model key)" : "Knowledge index not built"}
      </p>
      <p className="pl-4">{data.knowledge.indexed_sources} cited sources, {data.knowledge.chunk_count} passages</p>
    </div>
  );
}

export function AppShell() {
  const { settings, anonymous } = usePrivacy();
  const online = useOnline();
  useSpotlight();
  const label = (l: string) => (settings.discreet ? DISCREET_LABELS[l] ?? l : l);
  // Discreet mode: nothing health-related is on screen until she taps Open (once per tab session).
  const [discreetOpen, setDiscreetOpen] = useState(() => {
    try {
      return sessionStorage.getItem(DISCREET_OPEN_KEY) === "1";
    } catch {
      return false;
    }
  });
  const openDiscreet = () => {
    try {
      sessionStorage.setItem(DISCREET_OPEN_KEY, "1");
    } catch {
      /* storage unavailable */
    }
    setDiscreetOpen(true);
  };
  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[16.5rem_1fr] print:!block">
      <aside className="grain print:!hidden hidden overflow-hidden bg-plum-800 lg:sticky lg:top-0 lg:flex lg:h-dvh lg:flex-col lg:gap-9 lg:px-5 lg:py-8">
        <div aria-hidden className="pointer-events-none absolute -left-24 -top-24 -z-10 size-72 rounded-full bg-rose-500/25 blur-3xl" />
        <div className="px-2">
          <Brand tone="dark" />
        </div>
        <nav aria-label="Primary" className="flex flex-col gap-0.5">
          {nav.map(({ to, label: text, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                cn(
                  "group relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-[0.95rem] font-medium transition-colors",
                  isActive ? "bg-white/[0.09] text-white" : "text-plum-100/80 hover:bg-white/[0.05] hover:text-white",
                )
              }
            >
              {({ isActive }) => (
                <>
                  <span
                    aria-hidden
                    className={cn("absolute left-0 top-1/2 h-5 w-[3px] -translate-y-1/2 rounded-full bg-rose-500 transition-opacity", isActive ? "opacity-100" : "opacity-0")}
                  />
                  <Icon className="size-[18px]" aria-hidden />
                  {label(text)}
                </>
              )}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto space-y-4 px-2">
          <div className="-mx-2">
            <AnonymousSwitch />
          </div>
          <ThemeToggle />
          <QuickExit />
          <NavLink to="/privacy" className="flex items-center gap-2 text-sm font-medium text-plum-100/80 hover:text-white">
            <Shield className="size-4" aria-hidden /> Privacy and discreet mode
          </NavLink>
          {!settings.discreet && (
            <NavLink to="/welcome" className="flex items-center gap-2 text-sm font-medium text-plum-100/80 hover:text-white">
              <Info className="size-4" aria-hidden /> About SakhiSahay
            </NavLink>
          )}
          {!settings.discreet && <StatusPill />}
          <p className="text-xs leading-relaxed text-plum-200/80">Information from cited public sources. Not a substitute for a doctor.</p>
        </div>
      </aside>

      <div className="flex min-h-dvh flex-col">
        <header className="print:!hidden sticky top-0 z-30 flex items-center justify-between border-b border-ivory-300/60 bg-ivory-100/75 px-4 py-2.5 backdrop-blur-xl backdrop-saturate-150 lg:hidden">
          <Brand tone="light" />
          <div className="flex items-center gap-1">
            <QuickExit compact />
            <AnonymousButton />
            <ThemeButton />
            <NavLink to="/privacy" aria-label="Privacy and discreet mode" className="flex size-9 items-center justify-center rounded-xl text-ink-500 hover:bg-ivory-200">
              <Shield className="size-5" aria-hidden />
            </NavLink>
          </div>
        </header>
        <main className="flex-1 px-4 pb-28 pt-6 sm:px-6 lg:px-12 lg:pb-14 lg:pt-12 print:!p-0">
          <div className="mx-auto w-full max-w-6xl">
            {!online && (
              <p role="status" className="mb-6 flex items-center gap-2.5 rounded-2xl border border-amber-200 bg-amber-100 px-4 py-2.5 text-sm text-ink-700">
                <WifiOff className="size-5 shrink-0 text-amber-800" aria-hidden />
                <span>
                  <strong className="font-semibold text-ink-900">You're offline.</strong> The app still opens, but your records, answers and saving need a connection. Nothing about your health is stored on this phone.
                </span>
              </p>
            )}
            {anonymous && (
              <p role="status" className="mb-6 flex items-center gap-2.5 rounded-2xl border border-rose-200 bg-rose-100 px-4 py-2.5 text-sm text-ink-700">
                <GhostMark className="size-6 shrink-0 text-white" />
                <span>
                  <strong className="font-semibold text-ink-900">Anonymous mode.</strong> This tab does not read or save your health records. It ends when you close the tab.
                </span>
              </p>
            )}
            {settings.discreet && !discreetOpen ? <DiscreetCover onOpen={openDiscreet} /> : <Outlet />}
          </div>
        </main>
        <nav
          aria-label="Primary"
          className="print:!hidden fixed inset-x-3 bottom-[max(env(safe-area-inset-bottom),0.6rem)] z-40 grid grid-cols-6 rounded-2xl border border-white/60 bg-white/80 p-1 shadow-lift backdrop-blur-xl backdrop-saturate-150 lg:hidden"
        >
          {nav.map(({ to, label: text, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                cn(
                  "flex min-h-12 flex-col items-center justify-center gap-0.5 rounded-xl text-[0.7rem] font-medium transition-colors",
                  isActive ? "bg-plum-700 text-white" : "text-ink-500",
                )
              }
            >
              <Icon className="size-5" aria-hidden />
              {label(text).replace("Doctor Connect", "Doctors")}
            </NavLink>
          ))}
        </nav>
      </div>
    </div>
  );
}

const DISCREET_OPEN_KEY = "ss.discreetOpen";

/** A plain notes screen shown in discreet mode until she chooses to open the app. */
function DiscreetCover({ onOpen }: { onOpen: () => void }) {
  return (
    <section className="mx-auto max-w-xl rounded-2xl border border-ivory-300 bg-white p-6 text-ink-900">
      <h1 className="font-sans text-2xl font-semibold">Notes</h1>
      <p className="mt-1 text-sm text-ink-500">Nothing to show yet.</p>
      <button type="button" onClick={onOpen} className="mt-6 inline-flex h-10 items-center rounded-xl border border-ivory-300 px-4 text-sm font-medium text-ink-700 hover:bg-ivory-100">
        Open
      </button>
    </section>
  );
}
