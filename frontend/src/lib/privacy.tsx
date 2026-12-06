/**
 * Discreet mode for shared phones: neutral name and icon, an optional PIN lock and a quick exit.
 *
 * Honest scope: settings and the PIN hash live in this browser only. The lock stops a casual look at the
 * screen; it is not account security (the app has no login yet), and "Forgot PIN" can turn it off.
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

const KEY = "ss.privacy.v1";
const LOCKED_KEY = "ss.locked";
const UNLOCKED_KEY = "ss.unlocked";
export const ANON_KEY = "ss.anon";
const ITERATIONS = 150_000;
export const EXIT_URL = "https://www.google.com/search?q=weather+today";
const ORIGINAL_TITLE = "SakhiSahay - Your AI-powered women's health companion";
const ORIGINAL_ICON = "/favicon.svg";

export interface PrivacySettings {
  discreet: boolean;
  pinHash: string | null;
  salt: string | null;
  lockMinutes: number;
}

const DEFAULTS: PrivacySettings = { discreet: false, pinHash: null, salt: null, lockMinutes: 2 };

function load(): PrivacySettings {
  try {
    const raw = localStorage.getItem(KEY);
    return raw ? { ...DEFAULTS, ...JSON.parse(raw) } : DEFAULTS;
  } catch {
    return DEFAULTS;
  }
}

function save(s: PrivacySettings) {
  try {
    localStorage.setItem(KEY, JSON.stringify(s));
  } catch {
    /* storage unavailable: settings last for this visit only */
  }
}

function session(key: string, value?: string | null): string | null {
  try {
    if (value === undefined) return sessionStorage.getItem(key);
    if (value === null) sessionStorage.removeItem(key);
    else sessionStorage.setItem(key, value);
  } catch {
    /* ignore */
  }
  return null;
}

const b64 = (buf: ArrayBuffer | Uint8Array) => btoa(String.fromCharCode(...new Uint8Array(buf)));
const unb64 = (s: string) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));

export const pinSupported = () => typeof crypto !== "undefined" && !!crypto.subtle;

async function hashPin(pin: string, salt: string): Promise<string> {
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(pin), "PBKDF2", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: unb64(salt), iterations: ITERATIONS }, key, 256);
  return b64(bits);
}

interface PrivacyApi {
  settings: PrivacySettings;
  locked: boolean;
  setDiscreet: (on: boolean) => void;
  setLockMinutes: (m: number) => void;
  setPin: (pin: string) => Promise<void>;
  removePin: () => void;
  unlock: (pin: string) => Promise<boolean>;
  lock: () => void;
  quickExit: () => void;
  /** Anonymous mode: this tab neither reads nor saves her health records. Ends when the tab closes. */
  anonymous: boolean;
  setAnonymous: (on: boolean) => void;
}

const Ctx = createContext<PrivacyApi | null>(null);

const NEUTRAL_ICON =
  "data:image/svg+xml," +
  encodeURIComponent(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect x="5" y="3" width="22" height="26" rx="3" fill="#e9e4dc" stroke="#6b6460" stroke-width="2"/><path d="M10 11h12M10 16h12M10 21h8" stroke="#6b6460" stroke-width="2" stroke-linecap="round"/></svg>',
  );

export function PrivacyProvider({ children }: { children: ReactNode }) {
  const [settings, setSettings] = useState<PrivacySettings>(load);
  const [locked, setLocked] = useState<boolean>(() => {
    const s = load();
    if (!s.pinHash) return false;
    return session(LOCKED_KEY) === "1" || session(UNLOCKED_KEY) !== "1";
  });

  const [anonymous, setAnonState] = useState<boolean>(() => session(ANON_KEY) === "1");
  useEffect(() => {
    document.documentElement.classList.toggle("anon", anonymous);
  }, [anonymous]);
  const setAnonymous = useCallback((on: boolean) => {
    session(ANON_KEY, on ? "1" : null);
    setAnonState(on);
  }, []);

  const update = useCallback((patch: Partial<PrivacySettings>) => {
    setSettings((prev) => {
      const next = { ...prev, ...patch };
      save(next);
      return next;
    });
  }, []);

  const lock = useCallback(() => {
    if (!load().pinHash) return;
    session(LOCKED_KEY, "1");
    session(UNLOCKED_KEY, null);
    setLocked(true);
  }, []);

  const quickExit = useCallback(() => {
    session(LOCKED_KEY, "1");
    session(UNLOCKED_KEY, null);
    session("ss.discreetOpen", null);   // the plain notes cover is shown again next time
    window.location.replace(EXIT_URL); // replace: the Back button does not return here
  }, []);

  // Neutral tab title and icon while discreet mode is on.
  useEffect(() => {
    let link = document.querySelector<HTMLLinkElement>("link[rel='icon']");
    if (!link) {
      link = document.createElement("link");
      link.rel = "icon";
      document.head.appendChild(link);
    }
    document.title = settings.discreet ? "Notes" : ORIGINAL_TITLE;
    document.querySelector("link[rel='manifest']")?.setAttribute("href", settings.discreet ? "/manifest-notes.webmanifest" : "/manifest.webmanifest");
    document.querySelector("link[rel='apple-touch-icon']")?.setAttribute("href", settings.discreet ? "/icons/notes-apple-touch-icon.png" : "/icons/apple-touch-icon.png");
    document.querySelector("meta[name='apple-mobile-web-app-title']")?.setAttribute("content", settings.discreet ? "Notes" : "SakhiSahay");
    link.type = "image/svg+xml";
    link.href = settings.discreet ? NEUTRAL_ICON : ORIGINAL_ICON;
  }, [settings.discreet]);

  // Lock after inactivity, and as soon as the tab is hidden.
  useEffect(() => {
    if (!settings.pinHash || locked) return;
    let timer = window.setTimeout(lock, settings.lockMinutes * 60_000);
    const reset = () => {
      window.clearTimeout(timer);
      timer = window.setTimeout(lock, settings.lockMinutes * 60_000);
    };
    const onHide = () => document.visibilityState === "hidden" && lock();
    const events = ["pointerdown", "keydown", "scroll", "touchstart"] as const;
    events.forEach((e) => window.addEventListener(e, reset, { passive: true }));
    document.addEventListener("visibilitychange", onHide);
    return () => {
      window.clearTimeout(timer);
      events.forEach((e) => window.removeEventListener(e, reset));
      document.removeEventListener("visibilitychange", onHide);
    };
  }, [settings.pinHash, settings.lockMinutes, locked, lock]);

  // Quick exit from the keyboard: press Escape three times within 1.5 seconds (discreet mode).
  useEffect(() => {
    if (!settings.discreet) return;
    let presses: number[] = [];
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      const now = Date.now();
      presses = [...presses.filter((t) => now - t < 1500), now];
      if (presses.length >= 3) quickExit();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [settings.discreet, quickExit]);

  const value = useMemo<PrivacyApi>(
    () => ({
      settings,
      locked,
      setDiscreet: (on) => update({ discreet: on }),
      setLockMinutes: (m) => update({ lockMinutes: m }),
      setPin: async (pin) => {
        const salt = b64(crypto.getRandomValues(new Uint8Array(16)));
        update({ pinHash: await hashPin(pin, salt), salt });
        session(UNLOCKED_KEY, "1");
      },
      removePin: () => {
        update({ pinHash: null, salt: null });
        session(LOCKED_KEY, null);
        setLocked(false);
      },
      unlock: async (pin) => {
        const s = load();
        if (!s.pinHash || !s.salt) return true;
        const ok = (await hashPin(pin, s.salt)) === s.pinHash;
        if (ok) {
          session(LOCKED_KEY, null);
          session(UNLOCKED_KEY, "1");
          setLocked(false);
        }
        return ok;
      },
      lock,
      quickExit,
      anonymous,
      setAnonymous,
    }),
    [settings, locked, update, lock, quickExit, anonymous, setAnonymous],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function usePrivacy(): PrivacyApi {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("usePrivacy must be used inside PrivacyProvider");
  return ctx;
}

export const DISCREET_LABELS: Record<string, string> = {
  Home: "Home",
  Assistant: "Ask",
  Tracker: "Calendar",
  Checks: "Checks",
  Medicines: "Items",
  "Doctor Connect": "Help",
  Sources: "Library",
};
