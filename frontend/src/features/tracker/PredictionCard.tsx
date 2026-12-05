import { CalendarClock, Info } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { fmtDate } from "@/lib/dates";
import type { PeriodPrediction } from "@/lib/types";

const STATUS: Record<PeriodPrediction["status"], { label: string; tone: "plum" | "lavender" | "amber" | "rose" }> = {
  upcoming: { label: "Upcoming", tone: "lavender" },
  due: { label: "Could start any day", tone: "plum" },
  later_than_usual: { label: "Later than your usual range", tone: "amber" },
  period_now: { label: "Period in progress", tone: "rose" },
};

// Very late (beyond almost every cycle in the training data): no date is shown, because none would be reliable.
const noDate = (p: PeriodPrediction) => p.status !== "period_now" && (p.days_until < 0 || (p.status === "later_than_usual" && p.method !== "late_update"));

function headline(p: PeriodPrediction): string {
  if (p.status === "period_now") return `Next one expected around ${fmtDate(p.predicted_start, "d MMM")}`;
  if (noDate(p)) return "Later than your usual range";
  if (p.method === "late_update") return `Now most likely around ${fmtDate(p.predicted_start, "d MMM")}`;
  if (p.days_until === 0) return "Expected today";
  if (p.days_until > 0) return `In about ${p.days_until} day${p.days_until === 1 ? "" : "s"}`;
  return `Expected ${-p.days_until} day${p.days_until === -1 ? "" : "s"} ago`;
}

export function PredictionCard({ prediction, compact = false }: { prediction: PeriodPrediction; compact?: boolean }) {
  const s = STATUS[prediction.status];
  return (
    <div className="rounded-2xl border border-plum-100 bg-plum-50/60 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="flex items-center gap-2 text-xs font-semibold text-plum-500">
          <CalendarClock className="size-4" aria-hidden /> Next period
        </p>
        <Badge tone={s.tone}>{s.label}</Badge>
      </div>
      <p className="mt-2 font-display text-2xl font-semibold text-plum-800">{headline(prediction)}</p>
      {!noDate(prediction) && (
        <p className="text-sm text-ink-700">
          Most likely {fmtDate(prediction.predicted_start, "d MMM")}, range {fmtDate(prediction.window_start, "d MMM")} to{" "}
          {fmtDate(prediction.window_end, "d MMM")}
        </p>
      )}
      {prediction.method === "ovulation" && (
        <p className="mt-1 text-xs font-medium text-plum-600">Updated from your positive ovulation test</p>
      )}
      {prediction.status === "later_than_usual" && (
        <p className="mt-2 text-sm text-amber-800">
          Late periods are common and often settle by themselves. If you could be pregnant, a pregnancy test is a sensible
          next step; if periods stay irregular, mention it to a doctor.
        </p>
      )}
      {prediction.symptom_hint && <p className="mt-2 text-sm text-ink-700">{prediction.symptom_hint}</p>}
      {!compact && (
        <details className="mt-3 text-xs text-ink-500">
          <summary className="flex cursor-pointer items-center gap-1 font-medium text-ink-700">
            <Info className="size-3.5" aria-hidden /> How this is calculated
          </summary>
          <p className="mt-1.5 leading-relaxed">{prediction.basis}</p>
          <p className="mt-1.5 leading-relaxed">This predicts timing only. It is not a method of contraception.</p>
        </details>
      )}
    </div>
  );
}
