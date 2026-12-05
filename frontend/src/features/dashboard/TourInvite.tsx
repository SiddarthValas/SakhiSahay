import { useState } from "react";
import { Link } from "react-router-dom";
import { X } from "lucide-react";
import { WELCOMED_KEY } from "@/features/welcome/WelcomePage";

/** Optional tour: offered once to new visitors, never forced. "Not now" hides it for good. */
export function TourInvite() {
  const [open, setOpen] = useState(() => {
    try {
      return !localStorage.getItem(WELCOMED_KEY);
    } catch {
      return false;
    }
  });
  if (!open) return null;
  const dismiss = () => {
    try {
      localStorage.setItem(WELCOMED_KEY, "1");
    } catch {
      /* storage unavailable */
    }
    setOpen(false);
  };
  return (
    <div className="flex flex-wrap items-center gap-x-5 gap-y-3 rounded-2xl border border-ivory-300 bg-white px-5 py-4 shadow-soft">
      <p className="min-w-[16rem] flex-1 text-sm text-ink-700">
        <strong className="font-semibold text-ink-900">New here?</strong> Take a 30-second tour of what SakhiSahay does, or skip it and start logging.
      </p>
      <div className="flex items-center gap-2">
        <Link to="/welcome" className="inline-flex h-9 items-center rounded-xl bg-plum-700 px-4 text-sm font-medium text-white hover:bg-plum-800">
          Take the tour
        </Link>
        <button type="button" onClick={dismiss} className="inline-flex h-9 items-center gap-1.5 rounded-xl px-3 text-sm font-medium text-ink-500 hover:bg-ivory-200">
          <X className="size-4" aria-hidden /> Not now
        </button>
      </div>
    </div>
  );
}
