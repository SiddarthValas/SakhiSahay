import { useState } from "react";
import { format } from "date-fns";
import { BellRing, CalendarPlus, Download } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { downloadIcs, googleCalendarUrl, periodEvent, pillEvent, type CalEvent } from "@/lib/calendar";
import { usePrivacy } from "@/lib/privacy";
import type { PeriodPrediction } from "@/lib/types";

function AddButtons({ event, file }: { event: CalEvent; file: string }) {
  return (
    <div className="mt-2 flex flex-wrap gap-2">
      <a
        href={googleCalendarUrl(event)}
        target="_blank"
        rel="noreferrer"
        className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-plum-700 px-3 text-sm font-medium text-white hover:bg-plum-800"
      >
        <CalendarPlus className="size-4" aria-hidden /> Google Calendar
      </a>
      <button
        type="button"
        onClick={() => downloadIcs(event, file)}
        className="inline-flex h-9 items-center gap-1.5 rounded-xl px-3 text-sm font-medium text-plum-700 ring-1 ring-plum-200 hover:bg-plum-50"
      >
        <Download className="size-4" aria-hidden /> iPhone / other calendar
      </button>
    </div>
  );
}

/** Reminders go into her own phone calendar: reliable on any phone, offline, no notification server. */
export function Reminders({ prediction }: { prediction: PeriodPrediction | null | undefined }) {
  const { discreet } = usePrivacy().settings;
  const [time, setTime] = useState("21:00");
  const [label, setLabel] = useState("Take my iron tablet");
  const today = format(new Date(), "yyyy-MM-dd");
  return (
    <Card>
      <h2 className="flex items-center gap-2 font-sans text-base font-semibold text-ink-900">
        <BellRing className="size-5 text-plum-700" aria-hidden /> Reminders
      </h2>
      <p className="mt-1 text-sm text-ink-500">
        Added to your phone's calendar, so they ring even when SakhiSahay is closed or offline.
        {discreet && " Discreet mode is on, so the reminders will just say \"Reminder\"."}
      </p>

      <div className="mt-4">
        <p className="text-sm font-medium text-ink-900">Next period</p>
        {!prediction ? (
          <p className="mt-1 text-sm text-ink-500">Log a period first; the reminder uses your predicted dates.</p>
        ) : prediction.window_end < today ? (
          <p className="mt-1 text-sm text-ink-500">The predicted dates have passed. Log your latest period and the reminder will use the new dates.</p>
        ) : (
          <AddButtons
            event={periodEvent(prediction.window_start < today ? today : prediction.window_start, prediction.window_end, discreet)}
            file="period-reminder.ics"
          />
        )}
      </div>

      <div className="mt-5">
        <p className="text-sm font-medium text-ink-900">Daily tablet</p>
        <div className="mt-2 flex flex-wrap items-end gap-2">
          {!discreet && (
            <label className="grid gap-1 text-xs text-ink-500">
              What to take
              <input
                value={label}
                maxLength={60}
                onChange={(e) => setLabel(e.target.value)}
                className="h-9 w-56 rounded-xl border border-plum-200 bg-white px-3 text-sm text-ink-900"
              />
            </label>
          )}
          <label className="grid gap-1 text-xs text-ink-500">
            Time
            <input
              type="time"
              value={time}
              onChange={(e) => setTime(e.target.value || "21:00")}
              className="h-9 rounded-xl border border-plum-200 bg-white px-3 text-sm text-ink-900"
            />
          </label>
        </div>
        <AddButtons event={pillEvent(time, label, discreet)} file="daily-reminder.ics" />
      </div>
    </Card>
  );
}
