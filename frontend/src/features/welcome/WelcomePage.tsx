import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { CalendarHeart, ClipboardCheck, Languages, LockKeyhole, Pill, Stethoscope } from "lucide-react";
import { Mark } from "@/components/layout/AppShell";
import { GhostMark } from "@/components/privacy/Ghost";
import { useAuth } from "@/features/auth/AuthContext";
import { usePrivacy } from "@/lib/privacy";
import { markOnboarded } from "@/lib/profile";

export const WELCOMED_KEY = "ss.welcomed";

const reduceMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const ease = (t: number) => 1 - Math.pow(1 - t, 3);
const clamp = (v: number, a = 0, b = 1) => Math.min(b, Math.max(a, v));

const FEATURES = [
  {
    icon: CalendarHeart,
    title: "Know when your period is coming",
    text: "Log your periods and get a likely date with an honest range around it, learned from your own cycles.",
  },
  {
    icon: Languages,
    title: "Ask in Hindi, Hinglish or English",
    text: "Answers come from Indian and international health guidelines, with the source shown, and tell you plainly when to see a doctor.",
  },
  {
    icon: ClipboardCheck,
    title: "Check PCOS signs, without guessing",
    text: "Answer 11 plain questions at home (with optional ultrasound follicle counts) to see whether it is worth booking a gynaecologist.",
  },
  {
    icon: Pill,
    title: "Check prescribed generics & Re 1 pads",
    text: "Look up prescribed medicines on the Government of India Jan Aushadhi list and find the nearest Kendra.",
  },
  {
    icon: Stethoscope,
    title: "Walk into the clinic prepared",
    text: "One page summary of your cycles and symptoms for the doctor, and a free eSanjeevani video consult or a nearby specialist in a tap.",
  },
];

/**
 * Public welcome page. Scrolling starts inside the S of the name and pulls out
 * to the whole word, then the page explains what the app does.
 */
export function WelcomePage() {
  const track = useRef<HTMLDivElement>(null);
  const word = useRef<HTMLHeadingElement>(null);
  const letter = useRef<HTMLSpanElement>(null);
  const [p, setP] = useState(() => (reduceMotion() ? 1 : 0));
  const [origin, setOrigin] = useState("8% 50%");

  const navigate = useNavigate();
  const { authenticated } = useAuth();
  const { setAnonymous } = usePrivacy();
  const enterAnonymously = () => {
    setAnonymous(true);
    markOnboarded();
    navigate("/", { replace: true });
  };

  useEffect(() => {
    const prev = document.title;
    document.title = "SakhiSahay - a health companion that speaks your language";
    return () => {
      document.title = prev;
    };
  }, []);

  useLayoutEffect(() => {
    const place = () => {
      const w = word.current, l = letter.current;
      if (!w || !l) return;
      const ox = l.offsetLeft - w.clientLeft + l.offsetWidth * 0.5;
      const oy = l.offsetTop - w.clientTop + l.offsetHeight * 0.52;
      setOrigin(`${ox}px ${oy}px`);
    };
    place();
    document.fonts?.ready.then(place);
    window.addEventListener("resize", place);
    return () => window.removeEventListener("resize", place);
  }, []);

  useEffect(() => {
    if (reduceMotion()) return;
    let raf = 0;
    const read = () => {
      raf = 0;
      const el = track.current;
      if (!el) return;
      const span = el.offsetHeight - window.innerHeight;
      setP(clamp(-el.getBoundingClientRect().top / Math.max(1, span)));
    };
    const on = () => {
      if (!raf) raf = requestAnimationFrame(read);
    };
    read();
    window.addEventListener("scroll", on, { passive: true });
    window.addEventListener("resize", on);
    return () => {
      window.removeEventListener("scroll", on);
      window.removeEventListener("resize", on);
      cancelAnimationFrame(raf);
    };
  }, []);

  const zoom = ease(clamp(p / 0.7));
  const scale = Math.exp(Math.log(34) * (1 - zoom));
  const after = clamp((p - 0.62) / 0.25);

  return (
    <div className="bg-[#1a0a16] text-white">
      <header className="fixed inset-x-0 top-0 z-30 flex items-center justify-between px-5 py-4 sm:px-10">
        <span className="flex items-center gap-2.5 rounded-full bg-[#1a0a16]/75 py-1.5 pl-2 pr-4 ring-1 ring-white/10 backdrop-blur-md">
          <Mark className="size-7 text-white" />
          <span className="font-display text-lg font-semibold">SakhiSahay</span>
        </span>
        <div className="ml-auto flex flex-wrap justify-end gap-2">
          {authenticated ? (
            <Link to="/" className="rounded-full bg-[#d4317a] px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-[#b8246a]">
              Open app
            </Link>
          ) : (
            <>
              <Link to="/login" className="rounded-full bg-[#1a0a16]/75 px-4 py-2 text-sm font-medium text-white ring-1 ring-white/20 backdrop-blur-md transition-colors hover:bg-[#3a1632]">
                Log in
              </Link>
              <Link to="/signup" className="rounded-full bg-[#d4317a] px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-[#b8246a]">
                Sign up
              </Link>
              <button type="button" onClick={enterAnonymously} className="rounded-full bg-[#3a1632]/90 px-3.5 py-2 text-sm font-medium text-white ring-1 ring-white/15 backdrop-blur-md transition-colors hover:bg-[#582348]">
                Continue anonymously
              </button>
            </>
          )}
        </div>
      </header>

      <div ref={track} className="relative h-[320vh] motion-reduce:h-screen">
        <div className="grain sticky top-0 flex h-screen items-center justify-center overflow-hidden">
          <div className="pointer-events-none absolute left-1/2 top-1/2 size-[70vmax] -translate-x-1/2 -translate-y-1/2 rounded-full bg-[#d4317a] opacity-[0.16] blur-[120px]" style={{ opacity: 0.06 + after * 0.14 }} aria-hidden />
          <div className="relative flex flex-col items-center px-4">
            <h1
              ref={word}
              className="relative whitespace-nowrap font-display text-[16.5vw] font-bold leading-none tracking-[-0.055em] sm:text-[14vw] lg:text-[12.5vw]"
              style={{ transform: `scale(${scale})`, transformOrigin: origin }}
            >
              <span className="bg-[linear-gradient(110deg,#ff8ab8_0%,#e2367f_30%,#c42370_55%,#f0a644_100%)] bg-clip-text text-transparent">
                <span ref={letter}>S</span>akhiSahay
              </span>
            </h1>
            <p className="mt-6 max-w-[34ch] text-center text-lg leading-relaxed text-[#ecd3e1] sm:text-xl" style={{ opacity: after, transform: `translateY(${(1 - after) * 16}px)` }}>
              A health companion for Indian women. Track your cycle, ask in your own language, and know when to see a doctor.
            </p>
            <div className="mt-8 flex flex-wrap justify-center gap-3" style={{ opacity: after, pointerEvents: after > 0.5 ? "auto" : "none" }}>
              {authenticated ? (
                <Link to="/" className="inline-flex h-12 items-center rounded-full bg-[#d4317a] px-6 text-base font-semibold text-white shadow-[0_14px_40px_-14px_rgba(212,49,122,0.95)] transition-colors hover:bg-[#b8246a]">
                  Open my dashboard
                </Link>
              ) : (
                <>
                  <Link to="/signup" className="inline-flex h-12 items-center rounded-full bg-[#d4317a] px-6 text-base font-semibold text-white shadow-[0_14px_40px_-14px_rgba(212,49,122,0.95)] transition-colors hover:bg-[#b8246a]">
                    Sign up
                  </Link>
                  <Link to="/login" className="inline-flex h-12 items-center rounded-full bg-white/10 px-6 text-base font-medium text-white ring-1 ring-white/25 transition-colors hover:bg-white/15">
                    Log in
                  </Link>
                  <button type="button" onClick={enterAnonymously} className="inline-flex h-12 items-center gap-2 rounded-full pl-3 pr-6 text-base font-medium text-white ring-1 ring-white/20 transition-colors hover:bg-white/10">
                    <GhostMark className="size-8 text-white" /> Continue anonymously
                  </button>
                </>
              )}
            </div>
          </div>
          <p className="absolute bottom-8 left-1/2 -translate-x-1/2 text-sm text-white/70 motion-reduce:hidden" style={{ opacity: 1 - clamp(p * 8) }}>
            Scroll
            <span className="mx-auto mt-2 block h-8 w-px animate-pulse bg-white/50" aria-hidden />
          </p>
        </div>
      </div>

      <section id="how" className="relative bg-[#fbf5f8] px-5 py-24 text-[#2a1724] sm:px-10 sm:py-32 dark:bg-[#120910] dark:text-[#f7eef3]">
        <div className="mx-auto grid max-w-6xl gap-14 lg:grid-cols-[0.9fr_1.1fr] lg:gap-20">
          <div className="lg:sticky lg:top-28 lg:self-start">
            <h2 className="font-display text-4xl font-semibold leading-[1.05] tracking-[-0.03em] sm:text-6xl">
              Built for the questions women usually keep to themselves.
            </h2>
            <p className="mt-6 max-w-[46ch] text-lg leading-relaxed text-[#6b5563] dark:text-[#b9a5b1]">
              Sakhi means a close friend, sahay means help. It works the way a knowledgeable friend would: it listens, it is careful, and it says so when something needs a doctor.
            </p>
          </div>
          <ul className="divide-y divide-[#ead7e1] border-y border-[#ead7e1] dark:divide-white/10 dark:border-white/10">
            {FEATURES.map(({ icon: Icon, title, text }) => (
              <li key={title} className="group flex gap-5 py-8">
                <span className="flex size-12 shrink-0 items-center justify-center rounded-2xl bg-[#f6dbe8] text-[#a01f5a] transition-transform duration-300 group-hover:-rotate-6 dark:bg-white/[0.07] dark:text-[#f59ac2]">
                  <Icon className="size-6" aria-hidden />
                </span>
                <span>
                  <span className="block font-display text-2xl font-semibold tracking-[-0.02em]">{title}</span>
                  <span className="mt-2 block max-w-[52ch] text-base leading-relaxed text-[#6b5563] dark:text-[#b9a5b1]">{text}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="grain relative overflow-hidden bg-[#2a0f24] px-5 py-24 sm:px-10 sm:py-32">
        <div className="pointer-events-none absolute -right-40 -top-40 size-[36rem] rounded-full bg-[#e8a33d] opacity-[0.12] blur-[120px]" aria-hidden />
        <div className="relative mx-auto grid max-w-6xl items-center gap-12 lg:grid-cols-[auto_1fr]">
          <span className="flex size-24 items-center justify-center rounded-[2rem] bg-white/[0.07] ring-1 ring-white/10">
            <LockKeyhole className="size-10 text-[#f3c877]" aria-hidden />
          </span>
          <div>
            <h2 className="font-display text-3xl font-semibold leading-tight tracking-[-0.03em] sm:text-5xl">Private on a shared phone.</h2>
            <p className="mt-5 max-w-[60ch] text-lg leading-relaxed text-[#ecd3e1]">
              Lock it with a PIN, turn on discreet mode so it shows up as plain Notes, and leave in one tap if someone walks in. You can ask questions without your records being used, and download or delete everything at any time.
            </p>
          </div>
        </div>
      </section>

      <footer className="bg-[#1a0a16] px-5 py-20 text-center sm:px-10">
        <Mark className="mx-auto size-14 text-white" />
        <p className="mx-auto mt-6 max-w-[30ch] font-display text-3xl font-semibold tracking-[-0.03em] sm:text-4xl">Your cycle, your questions, your pace.</p>
        <div className="mt-9 flex flex-wrap justify-center gap-3">
          <Link to={authenticated ? "/" : "/signup"} className="inline-flex h-12 items-center rounded-full bg-[#d4317a] px-7 text-base font-semibold text-white transition-colors hover:bg-[#b8246a]">
            {authenticated ? "Open app" : "Sign up"}
          </Link>
          {!authenticated && (
            <button type="button" onClick={enterAnonymously} className="inline-flex h-12 items-center rounded-full px-6 text-base font-medium text-white ring-1 ring-white/20 transition-colors hover:bg-white/10">
              Continue anonymously
            </button>
          )}
        </div>
        <p className="mx-auto mt-14 max-w-[64ch] text-sm leading-relaxed text-white/60">
          SakhiSahay gives health information and screening, not a diagnosis. In an emergency call 108 (ambulance) or 112. Women's helpline: 181.
        </p>
      </footer>
    </div>
  );
}
