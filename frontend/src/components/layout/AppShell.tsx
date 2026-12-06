import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  Bell,
  BookOpenText,
  CalendarHeart,
  ChevronDown,
  ClipboardCheck,
  House,
  Info,
  LogIn,
  LogOut,
  Menu,
  MessageCircleHeart,
  NotebookPen,
  Pill,
  Shield,
  Stethoscope,
  UserPlus,
  WifiOff,
} from "lucide-react";
import { useAuth } from "@/features/auth/AuthContext";
import { api } from "@/lib/api";
import { cn } from "@/lib/cn";
import { DISCREET_LABELS, usePrivacy } from "@/lib/privacy";
import { useSpotlight } from "@/lib/useSpotlight";
import { ThemeButton, ThemeToggle } from "./ThemeToggle";
import { useOnline } from "@/lib/install";
import { AnonymousButton, AnonymousSwitch, GhostMark } from "@/components/privacy/Ghost";

const primaryNav = [
  { to: "/", label: "Home", icon: House, end: true },
  { to: "/assistant", label: "Assistant", icon: MessageCircleHeart },
  { to: "/tracker", label: "Tracker", icon: CalendarHeart },
  { to: "/checks", label: "Checks", icon: ClipboardCheck },
  { to: "/medicines", label: "Medicines", icon: Pill },
  { to: "/doctors", label: "Doctor Connect", icon: Stethoscope },
  { to: "/sources", label: "Sources", icon: BookOpenText },
];

const dropdownNav = [
  { to: "/medicines", label: "Medicines", description: "Jan Aushadhi generics & Re 1 pads", icon: Pill },
  { to: "/checks", label: "Checks", description: "PCOS self-check questionnaire", icon: ClipboardCheck },
  { to: "/doctors", label: "Doctor Connect", description: "Visit summary, eSanjeevani & clinics", icon: Stethoscope },
  { to: "/sources", label: "Sources", description: "Cited WHO, NHS, CDC & Indian guidelines", icon: BookOpenText },
  { to: "/privacy", label: "Privacy", description: "Discreet mode, PIN lock & data controls", icon: Shield },
];

const mobileBottomNav = [
  { to: "/", label: "Home", icon: House, end: true },
  { to: "/assistant", label: "Assistant", icon: MessageCircleHeart },
  { to: "/tracker", label: "Tracker", icon: CalendarHeart },
  { to: "/medicines", label: "Medicines", icon: Pill },
  { to: "/doctors", label: "Doctors", icon: Stethoscope },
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

/** Main navigation dropdown — accessible on both desktop and mobile with a clear Medicines entry. */
function MainNavDropdown({ label, compact = false }: { label: (l: string) => string; compact?: boolean }) {
  const [open, setOpen] = useState(false);
  const { pathname } = useLocation();
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!open) return;
    const onDocClick = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onDocClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDocClick);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        aria-expanded={open}
        aria-haspopup="menu"
        onClick={() => setOpen((v) => !v)}
        className={cn(
          "inline-flex items-center gap-1.5 rounded-xl font-medium transition-colors",
          compact
            ? "h-9 border border-ivory-300 bg-white px-2.5 text-xs text-ink-800 hover:bg-ivory-100"
            : "h-9 border border-ivory-300 bg-white px-3.5 text-sm text-ink-800 hover:border-plum-300 hover:text-plum-800",
        )}
      >
        <Menu className="size-4 text-plum-700" aria-hidden />
        <span>Explore</span>
        <ChevronDown className={cn("size-3.5 text-ink-400 transition-transform", open && "rotate-180")} aria-hidden />
      </button>

      {open && (
        <div
          role="menu"
          aria-label="Main navigation menu"
          className="absolute right-0 z-50 mt-2 w-72 rounded-2xl border border-ivory-300 bg-white p-2 shadow-lift"
        >
          {dropdownNav.map(({ to, label: text, description, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              role="menuitem"
              className={({ isActive }) =>
                cn(
                  "flex items-start gap-3 rounded-xl px-3 py-2.5 text-left transition-colors",
                  isActive ? "bg-plum-50 text-plum-900" : "text-ink-800 hover:bg-ivory-100",
                )
              }
            >
              <span className="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-lg bg-plum-100 text-plum-700">
                <Icon className="size-4" aria-hidden />
              </span>
              <span className="min-w-0">
                <span className="block text-sm font-semibold">{label(text)}</span>
                <span className="block text-xs text-ink-500">{description}</span>
              </span>
            </NavLink>
          ))}
        </div>
      )}
    </div>
  );
}

/** Top-right notification bell showing due period, ovulation (pregnancy planning), and complication alerts. */
function NotificationBell({ discreet }: { discreet: boolean }) {
  const [open, setOpen] = useState(false);
  const [seenIds, setSeenIds] = useState<string[]>([]);
  const { pathname } = useLocation();
  const ref = useRef<HTMLDivElement>(null);

  const due = useQuery({
    queryKey: ["notifications", "due", discreet],
    queryFn: () => api.dueNotifications(discreet),
    refetchInterval: 60_000,
  });

  const items = due.data?.notifications ?? [];
  const unreadCount = items.filter((n) => !seenIds.includes(n.id)).length;
  const hasUrgent = items.some((n) => n.severity === "urgent" && !seenIds.includes(n.id));

  useEffect(() => {
    setOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!open) return;
    const onDocClick = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onDocClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDocClick);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  function toggle() {
    setOpen((v) => {
      const next = !v;
      if (next && items.length) setSeenIds(items.map((i) => i.id));
      return next;
    });
  }

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={toggle}
        aria-expanded={open}
        aria-label={unreadCount ? `Notifications (${unreadCount} new)` : "Notifications"}
        className="relative flex size-9 items-center justify-center rounded-xl border border-ivory-300 bg-white text-ink-700 hover:border-plum-300 hover:text-plum-800"
      >
        <Bell className="size-4" aria-hidden />
        {unreadCount > 0 && (
          <span
            className={cn(
              "absolute -right-1 -top-1 flex min-w-4 items-center justify-center rounded-full px-1 text-[0.65rem] font-bold text-white",
              hasUrgent ? "bg-rose-600" : "bg-plum-700",
            )}
          >
            {unreadCount}
          </span>
        )}
      </button>

      {open && (
        <div
          role="region"
          aria-label="Notifications"
          className="absolute right-0 z-50 mt-2 w-80 max-w-[calc(100vw-2rem)] rounded-2xl border border-ivory-300 bg-white p-3 shadow-lift"
        >
          <div className="mb-2 flex items-center justify-between px-1">
            <p className="text-sm font-semibold text-ink-900">Notifications</p>
            <Link to="/tracker" className="text-xs font-medium text-plum-700 hover:underline">
              Manage reminders
            </Link>
          </div>
          {items.length === 0 ? (
            <p className="rounded-xl bg-ivory-50 px-3 py-4 text-center text-xs text-ink-500">
              You're all caught up — no period, ovulation, or health alerts due today.
            </p>
          ) : (
            <ul className="max-h-80 space-y-2 overflow-y-auto">
              {items.map((n) => (
                <li
                  key={n.id}
                  className={cn(
                    "rounded-xl border p-2.5 text-xs",
                    n.severity === "urgent"
                      ? "border-rose-200 bg-rose-50/80 text-rose-950"
                      : n.severity === "advisory"
                        ? "border-amber-200 bg-amber-50/80 text-amber-950"
                        : n.kind === "ovulation_window"
                          ? "border-sage-200 bg-sage-50/80 text-sage-950"
                          : "border-plum-100 bg-plum-50/50 text-ink-900",
                  )}
                >
                  <p className="flex items-center gap-1.5 font-semibold">
                    {n.severity !== "info" && <AlertTriangle className="size-3.5 shrink-0" aria-hidden />}
                    {n.title}
                  </p>
                  <p className="mt-1 leading-relaxed opacity-90">{n.body}</p>
                  <Link to={n.action_url} className="mt-1.5 inline-block font-semibold underline underline-offset-2">
                    {n.action_label}
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}

export function AppShell() {
  const { settings, anonymous, setAnonymous } = usePrivacy();
  const { authenticated, session, logout } = useAuth();
  const navigate = useNavigate();
  const online = useOnline();
  useSpotlight();
  const label = (l: string) => (settings.discreet ? DISCREET_LABELS[l] ?? l : l);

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

  async function handleLogout() {
    await logout();
    setAnonymous(false);
    navigate("/welcome", { replace: true });
  }

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[16.5rem_1fr] print:!block">
      <aside className="grain print:!hidden hidden overflow-hidden bg-plum-800 lg:sticky lg:top-0 lg:flex lg:h-dvh lg:flex-col lg:gap-7 lg:px-5 lg:py-8">
        <div aria-hidden className="pointer-events-none absolute -left-24 -top-24 -z-10 size-72 rounded-full bg-rose-500/25 blur-3xl" />
        <div className="px-2">
          <Brand tone="dark" />
        </div>
        <nav aria-label="Primary" className="flex flex-col gap-0.5">
          {primaryNav.map(({ to, label: text, icon: Icon, end }) => (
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
        <div className="mt-auto space-y-3.5 px-2">
          {authenticated ? (
            <div className="rounded-xl bg-white/[0.08] p-3 text-xs text-plum-100">
              <p className="truncate font-semibold text-white">{session.display_name || "Signed in"}</p>
              {session.email && <p className="truncate text-plum-200">{session.email}</p>}
              <button
                type="button"
                onClick={handleLogout}
                className="mt-2 inline-flex items-center gap-1.5 text-xs font-medium text-rose-200 hover:text-white"
              >
                <LogOut className="size-3.5" aria-hidden /> Log out
              </button>
            </div>
          ) : (
            <div className="flex gap-2">
              <Link to="/login" className="inline-flex h-9 flex-1 items-center justify-center gap-1.5 rounded-xl bg-white/10 text-xs font-semibold text-white hover:bg-white/15">
                <LogIn className="size-3.5" aria-hidden /> Log in
              </Link>
              <Link to="/signup" className="inline-flex h-9 flex-1 items-center justify-center gap-1.5 rounded-xl bg-rose-500 text-xs font-semibold text-white hover:bg-rose-600">
                <UserPlus className="size-3.5" aria-hidden /> Sign up
              </Link>
            </div>
          )}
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
        </div>
      </aside>

      <div className="flex min-h-dvh flex-col">
        {/* Desktop utility bar with Explore dropdown, notification bell & account controls */}
        <header className="print:!hidden sticky top-0 z-30 hidden items-center justify-end gap-3 border-b border-ivory-300/60 bg-ivory-100/80 px-10 py-2.5 backdrop-blur-xl lg:flex">
          <MainNavDropdown label={label} />
          {authenticated && !anonymous && <NotificationBell discreet={settings.discreet} />}
          {authenticated ? (
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex h-9 items-center gap-1.5 rounded-xl border border-ivory-300 bg-white px-3 text-xs font-medium text-ink-700 hover:bg-ivory-100"
            >
              <LogOut className="size-3.5" aria-hidden /> Log out
            </button>
          ) : (
            <div className="flex items-center gap-2">
              <Link to="/login" className="inline-flex h-9 items-center rounded-xl border border-ivory-300 bg-white px-3 text-xs font-semibold text-ink-800 hover:bg-ivory-100">
                Log in
              </Link>
              <Link to="/signup" className="inline-flex h-9 items-center rounded-xl bg-plum-700 px-3 text-xs font-semibold text-white hover:bg-plum-800">
                Sign up
              </Link>
            </div>
          )}
        </header>

        {/* Mobile header with Explore dropdown & quick controls */}
        <header className="print:!hidden sticky top-0 z-30 flex items-center justify-between border-b border-ivory-300/60 bg-ivory-100/75 px-4 py-2.5 backdrop-blur-xl backdrop-saturate-150 lg:hidden">
          <Brand tone="light" />
          <div className="flex items-center gap-1.5">
            <MainNavDropdown label={label} compact />
            {authenticated && !anonymous && <NotificationBell discreet={settings.discreet} />}
            <QuickExit compact />
            <AnonymousButton />
            <ThemeButton />
            {authenticated ? (
              <button
                type="button"
                onClick={handleLogout}
                aria-label="Log out"
                className="flex size-9 items-center justify-center rounded-xl text-ink-500 hover:bg-ivory-200"
              >
                <LogOut className="size-5" aria-hidden />
              </button>
            ) : (
              <Link to="/login" aria-label="Log in" className="flex size-9 items-center justify-center rounded-xl text-plum-700 hover:bg-ivory-200">
                <LogIn className="size-5" aria-hidden />
              </Link>
            )}
          </div>
        </header>

        <main className="flex-1 px-4 pb-28 pt-6 sm:px-6 lg:px-12 lg:pb-14 lg:pt-10 print:!p-0">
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
          className="print:!hidden fixed inset-x-3 bottom-[max(env(safe-area-inset-bottom),0.6rem)] z-40 grid grid-cols-5 rounded-2xl border border-white/60 bg-white/85 p-1 shadow-lift backdrop-blur-xl backdrop-saturate-150 lg:hidden"
        >
          {mobileBottomNav.map(({ to, label: text, icon: Icon, end }) => (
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
              {label(text)}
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
