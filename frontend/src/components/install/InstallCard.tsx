import { useState } from "react";
import { Share, Smartphone, X } from "lucide-react";
import { useInstall } from "@/lib/install";
import { usePrivacy } from "@/lib/privacy";

const KEY = "ss.installDismissed";

/** Home-screen invitation: one-tap install on Android/Chrome, instructions on iPhone. Dismissible. */
export function InstallCard() {
  const { canPrompt, iosHint, install } = useInstall();
  const { discreet } = usePrivacy().settings;
  const [hidden, setHidden] = useState(() => {
    try {
      return localStorage.getItem(KEY) === "1";
    } catch {
      return false;
    }
  });
  if (hidden || (!canPrompt && !iosHint)) return null;
  const dismiss = () => {
    setHidden(true);
    try {
      localStorage.setItem(KEY, "1");
    } catch {
      /* ignore */
    }
  };
  const name = discreet ? "this app" : "SakhiSahay";
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-3 rounded-2xl border border-ivory-300 bg-white px-5 py-4 shadow-soft">
      <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-plum-100 text-plum-700">
        <Smartphone className="size-5" aria-hidden />
      </span>
      <p className="min-w-[14rem] flex-1 text-sm text-ink-700">
        <strong className="font-semibold text-ink-900">Add {name} to your home screen.</strong>{" "}
        {iosHint ? (
          <>
            Tap <Share className="inline size-4 align-text-bottom" aria-label="Share" /> then "Add to Home Screen".
          </>
        ) : (
          <>It opens like an app, even without internet{discreet ? ", and shows up as Notes" : ""}.</>
        )}
      </p>
      <div className="flex items-center gap-2">
        {canPrompt && (
          <button type="button" onClick={() => void install()} className="inline-flex h-9 items-center rounded-xl bg-plum-700 px-4 text-sm font-medium text-white hover:bg-plum-800">
            Install
          </button>
        )}
        <button type="button" onClick={dismiss} aria-label="Not now" className="flex size-9 items-center justify-center rounded-xl text-ink-400 hover:bg-ivory-200">
          <X className="size-4" aria-hidden />
        </button>
      </div>
    </div>
  );
}
