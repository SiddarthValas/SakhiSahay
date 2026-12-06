import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { format } from "date-fns";
import { Bell, BellRing, CalendarPlus, CheckCircle2, Download } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { api } from "@/lib/api";
import { downloadIcs, googleCalendarUrl, ovulationEvent, periodEvent, pillEvent, type CalEvent } from "@/lib/calendar";
import { usePrivacy } from "@/lib/privacy";
import type { FertileWindow, PeriodPrediction } from "@/lib/types";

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

/** Reminders: calendar events (offline, reliable) + optional browser notifications for period, ovulation & complication alerts. */
export function Reminders({
  prediction,
  fertileWindow,
  planningPregnancy = false,
}: {
  prediction: PeriodPrediction | null | undefined;
  fertileWindow?: FertileWindow | null;
  planningPregnancy?: boolean;
}) {
  const { discreet } = usePrivacy().settings;
  const [time, setTime] = useState("21:00");
  const [label, setLabel] = useState("Take my iron tablet");
  const [notifStatus, setNotifStatus] = useState<string>(() =>
    typeof Notification === "undefined" ? "unsupported" : Notification.permission,
  );
  const [pushMessage, setPushMessage] = useState<string | null>(null);
  const today = format(new Date(), "yyyy-MM-dd");

  const due = useQuery({
    queryKey: ["notifications", "due", discreet],
    queryFn: () => api.dueNotifications(discreet),
  });

  async function enableBrowserAlerts() {
    if (typeof Notification === "undefined") {
      setPushMessage("This browser does not support desktop/mobile notifications. Use the calendar buttons below.");
      return;
    }
    const perm = await Notification.requestPermission();
    setNotifStatus(perm);
    if (perm !== "granted") {
      setPushMessage("Notifications were blocked. You can still add reminders to your phone calendar below.");
      return;
    }
    const items = due.data?.notifications ?? [];
    if (items.length > 0) {
      const top = items[0];
      new Notification(top.title, { body: top.body });
      setPushMessage(`Alerts enabled — sent your current alert: "${top.title}".`);
    } else {
      new Notification(discreet ? "Reminders enabled" : "SakhiSahay alerts enabled", {
        body: discreet
          ? "You will receive discreet cycle reminders when due."
          : "You will be notified for upcoming periods, ovulation windows (when planning pregnancy), and complication alerts.",
      });
      setPushMessage("Browser alerts enabled for upcoming periods, ovulation phase, and complication alerts.");
    }
  }

  return (
    <Card>
      <h2 className="flex items-center gap-2 font-sans text-base font-semibold text-ink-900">
        <BellRing className="size-5 text-plum-700" aria-hidden /> Notifications &amp; reminders
      </h2>
      <p className="mt-1 text-sm text-ink-500">
        Get browser alerts for upcoming periods, ovulation phase (when planning pregnancy), and logged complications—or add events directly to your phone calendar.
        {discreet && " Discreet mode is on, so alerts use neutral wording."}
      </p>

      <div className="mt-4 rounded-xl border border-ivory-200 bg-ivory-50 p-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="text-sm font-medium text-ink-900">Instant browser alerts</p>
            <p className="text-xs text-ink-500">
              {due.data?.notifications.length
                ? `${due.data.notifications.length} active alert(s) today`
                : "No urgent alerts due today"}
            </p>
          </div>
          {notifStatus === "granted" ? (
            <button
              type="button"
              onClick={enableBrowserAlerts}
              className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-sage-100 px-3 text-xs font-semibold text-sage-800 hover:bg-sage-200"
            >
              <CheckCircle2 className="size-4" aria-hidden /> Enabled · Test alert
            </button>
          ) : (
            <button
              type="button"
              onClick={enableBrowserAlerts}
              className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-plum-700 px-3 text-xs font-semibold text-white hover:bg-plum-800"
            >
              <Bell className="size-4" aria-hidden /> Enable alerts
            </button>
          )}
        </div>
        {pushMessage && <p className="mt-2 text-xs text-ink-600">{pushMessage}</p>}
      </div>

      <div className="mt-4">
        <p className="text-sm font-medium text-ink-900">Next period (phone calendar)</p>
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

      {planningPregnancy && fertileWindow && fertileWindow.window_end >= today && (
        <div className="mt-5">
          <p className="text-sm font-medium text-ink-900">Ovulation / fertile window (pregnancy planning)</p>
          <p className="mt-0.5 text-xs text-ink-500">
            Adds your estimated fertile window (cycle days {fertileWindow.cycle_day_start}–{fertileWindow.cycle_day_end}) with a day-before reminder.
          </p>
          <AddButtons
            event={ovulationEvent(
              fertileWindow.window_start < today ? today : fertileWindow.window_start,
              fertileWindow.window_end,
              fertileWindow.estimated_ovulation,
              discreet,
            )}
            file="ovulation-window.ics"
          />
        </div>
      )}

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
