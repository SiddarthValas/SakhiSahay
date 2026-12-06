/**
 * Reminders as calendar events: they work on every phone, offline, without a notification server.
 * Two routes: a Google Calendar link (Android) and an .ics file (iPhone, Outlook, other calendars).
 * In discreet mode the event titles are neutral.
 */
import { addDays, format, parseISO } from "date-fns";

export interface CalEvent {
  title: string;
  details: string;
  allDay?: { start: string; endExclusive: string }; // yyyy-MM-dd
  daily?: { time: string }; // HH:mm, repeats every day from today
  alarmMinutesBefore?: number;
}

const ymd = (iso: string) => iso.replace(/-/g, "");
const esc = (s: string) => s.replace(/\\/g, "\\\\").replace(/;/g, "\\;").replace(/,/g, "\\,").replace(/\n/g, "\\n");

function startDate(time: string, base = new Date()): Date {
  const [h, m] = time.split(":").map(Number);
  const d = new Date(base);
  d.setHours(h, m, 0, 0);
  return d;
}

const stampLocal = (d: Date) => format(d, "yyyyMMdd'T'HHmmss");

function localStart(time: string) {
  return stampLocal(startDate(time));
}

/** Start and end of a 10-minute daily reminder; the end rolls over midnight (23:59 -> 00:09 next day). */
export function dailyWindow(time: string, base = new Date()): [string, string] {
  const start = startDate(time, base);
  return [stampLocal(start), stampLocal(new Date(start.getTime() + 10 * 60_000))];
}

export function googleCalendarUrl(ev: CalEvent): string {
  const p = new URLSearchParams({ action: "TEMPLATE", text: ev.title, details: ev.details });
  if (ev.allDay) p.set("dates", `${ymd(ev.allDay.start)}/${ymd(ev.allDay.endExclusive)}`);
  if (ev.daily) {
    const [start, end] = dailyWindow(ev.daily.time);
    p.set("dates", `${start}/${end}`);
    p.set("recur", "RRULE:FREQ=DAILY");
    p.set("ctz", Intl.DateTimeFormat().resolvedOptions().timeZone || "Asia/Kolkata");
  }
  return `https://calendar.google.com/calendar/render?${p.toString()}`;
}

export function icsFile(ev: CalEvent): string {
  const stamp = new Date().toISOString().replace(/[-:]/g, "").replace(/\.\d+/, "");
  const lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//SakhiSahay//Reminders//EN", "CALSCALE:GREGORIAN", "BEGIN:VEVENT",
    `UID:${crypto.randomUUID?.() ?? Date.now()}@sakhisahay`, `DTSTAMP:${stamp}`, `SUMMARY:${esc(ev.title)}`, `DESCRIPTION:${esc(ev.details)}`];
  if (ev.allDay) lines.push(`DTSTART;VALUE=DATE:${ymd(ev.allDay.start)}`, `DTEND;VALUE=DATE:${ymd(ev.allDay.endExclusive)}`);
  if (ev.daily) {
    const start = localStart(ev.daily.time);
    lines.push(`DTSTART:${start}`, `DURATION:PT10M`, "RRULE:FREQ=DAILY");
  }
  if (ev.alarmMinutesBefore !== undefined) {
    lines.push("BEGIN:VALARM", "ACTION:DISPLAY", `DESCRIPTION:${esc(ev.title)}`, `TRIGGER:-PT${ev.alarmMinutesBefore}M`, "END:VALARM");
  }
  lines.push("END:VEVENT", "END:VCALENDAR");
  return lines.join("\r\n") + "\r\n";
}

export function downloadIcs(ev: CalEvent, filename: string) {
  const blob = new Blob([icsFile(ev)], { type: "text/calendar;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** The likely window for the next period as an all-day event, with an alert the evening before. */
export function periodEvent(windowStart: string, windowEnd: string, discreet: boolean): CalEvent {
  return {
    title: discreet ? "Reminder" : "Period may start (SakhiSahay)",
    details: discreet ? "" : `Likely between ${format(parseISO(windowStart), "d MMM")} and ${format(parseISO(windowEnd), "d MMM")}. Keep pads handy.`,
    allDay: { start: windowStart, endExclusive: format(addDays(parseISO(windowEnd), 1), "yyyy-MM-dd") },
    alarmMinutesBefore: 15 * 60, // 9 am the day before an all-day event
  };
}

export function pillEvent(time: string, label: string, discreet: boolean): CalEvent {
  return {
    title: discreet ? "Reminder" : label.trim() || "Take my tablet",
    details: discreet ? "" : "Daily reminder set from SakhiSahay.",
    daily: { time },
    alarmMinutesBefore: 0,
  };
}

/** Estimated fertile / ovulation window for pregnancy planning, with an alert the evening before. */
export function ovulationEvent(windowStart: string, windowEnd: string, estimatedOvulation: string, discreet: boolean): CalEvent {
  return {
    title: discreet ? "Cycle reminder" : "Fertile / ovulation window (SakhiSahay)",
    details: discreet
      ? ""
      : `Estimated fertile window: ${format(parseISO(windowStart), "d MMM")} to ${format(parseISO(windowEnd), "d MMM")} (estimated ovulation around ${format(parseISO(estimatedOvulation), "d MMM")}). Consider logging an ovulation (LH) test strip.`,
    allDay: { start: windowStart, endExclusive: format(addDays(parseISO(windowEnd), 1), "yyyy-MM-dd") },
    alarmMinutesBefore: 15 * 60,
  };
}
