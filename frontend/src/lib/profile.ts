/**
 * Answers from the setup questions. Kept in this browser only (never sent to the server),
 * and cleared by "Delete everything".
 */
import type { LanguageChoice, LifeStage } from "./types";

export type Goal = "track" | "ask" | "pcos" | "anaemia" | "doctor";

export interface Profile {
  name?: string;
  goals?: Goal[];
  language?: LanguageChoice;
  lifeStage?: LifeStage | null;
}

const KEY = "ss.profile.v1";
export const ONBOARDED_KEY = "ss.onboarded";
let accountId: string | null = null;

export function setProfileAccount(id: string | null) {
  accountId = id;
}

export function scoped(key: string) {
  return accountId ? `${key}.${accountId}` : key;
}

export function loadProfile(): Profile {
  try {
    return JSON.parse(localStorage.getItem(scoped(KEY)) ?? "{}") as Profile;
  } catch {
    return {};
  }
}

export function saveProfile(p: Profile) {
  try {
    localStorage.setItem(scoped(KEY), JSON.stringify(p));
  } catch {
    /* storage unavailable */
  }
}

/** A doctor note the user chose to attach to her Doctor Connect summary (this browser only). */
const NOTE_KEY = "ss.visitNoteForSummary";

export function loadAttachedNote(): { text: string; saved: string } | null {
  try {
    const raw = localStorage.getItem(scoped(NOTE_KEY));
    return raw ? (JSON.parse(raw) as { text: string; saved: string }) : null;
  } catch {
    return null;
  }
}

export function saveAttachedNote(text: string | null) {
  try {
    if (text && text.trim()) localStorage.setItem(scoped(NOTE_KEY), JSON.stringify({ text, saved: new Date().toISOString() }));
    else localStorage.removeItem(scoped(NOTE_KEY));
  } catch {
    /* storage unavailable */
  }
}

export function clearProfile() {
  saveAttachedNote(null);
  try {
    localStorage.removeItem(scoped(KEY));
  } catch {
    /* ignore */
  }
}

export function isOnboarded(): boolean {
  try {
    return localStorage.getItem(scoped(ONBOARDED_KEY)) === "1";
  } catch {
    return true;
  }
}

export function markOnboarded() {
  try {
    localStorage.setItem(scoped(ONBOARDED_KEY), "1");
  } catch {
    /* ignore */
  }
}

/** Advice language for the checks, from the setup answer ("auto" falls back to English). */
export function adviceLanguage(): "en" | "hi" | "hinglish" {
  const l = loadProfile().language;
  return l === "hi" || l === "hinglish" ? l : "en";
}
