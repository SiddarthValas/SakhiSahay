import { Ghost as GhostIcon } from "lucide-react";
import { Link } from "react-router-dom";
import { cn } from "@/lib/cn";
import { usePrivacy } from "@/lib/privacy";

/** The anonymous-mode mark: a small ghost with a soft glow. */
export function GhostMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 40 40" className={className} aria-hidden>
      <defs>
        <radialGradient id="ghost-glow" cx="50%" cy="45%" r="55%">
          <stop offset="0%" stopColor="#8a7cf5" stopOpacity="0.55" />
          <stop offset="100%" stopColor="#8a7cf5" stopOpacity="0" />
        </radialGradient>
      </defs>
      <circle cx="20" cy="19" r="19" fill="url(#ghost-glow)" />
      <path
        d="M20 6.5c-6.4 0-10.5 4.6-10.5 10.6v14.7c0 .9 1 1.4 1.7.8l2-1.7c.4-.3.9-.3 1.3 0l2.1 1.8c.4.3.9.3 1.3 0l2.1-1.8c.4-.3.9-.3 1.3 0l2.1 1.8c.4.3.9.3 1.3 0l2.1-1.8c.4-.3.9-.3 1.3 0l2 1.7c.7.6 1.7.1 1.7-.8V17.1C30.5 11.1 26.4 6.5 20 6.5Z"
        fill="currentColor"
      />
      <ellipse cx="16.2" cy="17.6" rx="1.7" ry="2.3" fill="#201d33" />
      <ellipse cx="23.8" cy="17.6" rx="1.7" ry="2.3" fill="#201d33" />
    </svg>
  );
}

/** Switch for the sidebar (dark surface). */
export function AnonymousSwitch() {
  const { anonymous, setAnonymous } = usePrivacy();
  return (
    <button
      type="button"
      role="switch"
      aria-checked={anonymous}
      onClick={() => setAnonymous(!anonymous)}
      className={cn(
        "flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm font-medium transition-colors",
        anonymous ? "bg-white/[0.1] text-white" : "text-plum-100/80 hover:bg-white/[0.05] hover:text-white",
      )}
    >
      <GhostIcon className="size-[18px]" aria-hidden />
      <span className="flex-1">Anonymous mode</span>
      <span className={cn("relative h-5 w-9 rounded-full transition-colors", anonymous ? "bg-rose-500" : "bg-white/20")} aria-hidden>
        <span className={cn("absolute top-0.5 size-4 rounded-full bg-white shadow transition-[left]", anonymous ? "left-[1.15rem]" : "left-0.5")} />
      </span>
    </button>
  );
}

/** Icon button for the mobile header. */
export function AnonymousButton() {
  const { anonymous, setAnonymous } = usePrivacy();
  return (
    <button
      type="button"
      aria-pressed={anonymous}
      aria-label={anonymous ? "Turn off anonymous mode" : "Turn on anonymous mode"}
      onClick={() => setAnonymous(!anonymous)}
      className={cn("flex size-9 items-center justify-center rounded-xl transition-colors", anonymous ? "bg-rose-500 text-white" : "text-ink-500 hover:bg-ivory-200")}
    >
      <GhostIcon className="size-5" aria-hidden />
    </button>
  );
}

/** Shown in place of record-based pages while anonymous. */
export function AnonymousNotice({ title, text }: { title: string; text: string }) {
  const { setAnonymous } = usePrivacy();
  return (
    <section className="grain relative overflow-hidden rounded-[2rem] bg-plum-800 px-6 py-12 text-center text-white shadow-lift sm:px-12 sm:py-16">
      <div className="pointer-events-none absolute left-1/2 top-0 -z-10 size-96 -translate-x-1/2 -translate-y-1/3 rounded-full bg-rose-500/30 blur-3xl" aria-hidden />
      <GhostMark className="mx-auto size-16 text-white" />
      <h1 className="mt-5 text-3xl font-semibold sm:text-4xl">{title}</h1>
      <p className="mx-auto mt-3 max-w-[52ch] text-base leading-relaxed text-plum-100/90">{text}</p>
      <div className="mt-7 flex flex-wrap justify-center gap-3">
        <Link to="/assistant" className="inline-flex h-11 items-center rounded-2xl bg-rose-500 px-5 text-sm font-semibold text-white hover:bg-rose-700">
          Ask a question anonymously
        </Link>
        <button type="button" onClick={() => setAnonymous(false)} className="inline-flex h-11 items-center rounded-2xl bg-white/10 px-5 text-sm font-medium text-white ring-1 ring-white/20 hover:bg-white/15">
          Turn off anonymous mode
        </button>
      </div>
    </section>
  );
}
