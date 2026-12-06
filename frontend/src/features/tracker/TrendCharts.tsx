import { format, parseISO } from "date-fns";
import { BarChart3 } from "lucide-react";
import { Card, CardHeader } from "@/components/ui/Card";
import type { CycleTrendPoint, SymptomTrendPoint } from "@/lib/types";

export function TrendCharts({
  cycleTrend,
  symptomTrend,
}: {
  cycleTrend: CycleTrendPoint[];
  symptomTrend: SymptomTrendPoint[];
}) {
  if (!cycleTrend.length && !symptomTrend.length) return null;

  const maxCycle = Math.max(38, ...cycleTrend.map((c) => c.length_days));
  const maxSymptom = Math.max(1, ...symptomTrend.map((s) => s.days));

  return (
    <Card>
      <CardHeader
        title="Cycle & symptom trends"
        description="Visual summary from your logged history (normal cycle range: 21–35 days)."
      />
      <div className="space-y-6">
        {cycleTrend.length > 0 && (
          <div>
            <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-ink-500">
              <BarChart3 className="size-3.5 text-plum-700" aria-hidden /> Recent cycle lengths (days)
            </p>
            <div className="flex items-end gap-2 rounded-2xl bg-ivory-50 p-4" role="img" aria-label="Bar chart of recent cycle lengths">
              {cycleTrend.map((pt) => {
                const heightPct = Math.max(18, Math.round((pt.length_days / maxCycle) * 100));
                return (
                  <div key={pt.start_date} className="flex flex-1 flex-col items-center gap-1">
                    <span className="text-[0.7rem] font-semibold text-ink-700">{pt.length_days}d</span>
                    <div className="flex h-28 w-full items-end justify-center">
                      <div
                        className={`w-full max-w-9 rounded-t-lg transition-all ${
                          pt.normal_range ? "bg-plum-600" : "bg-amber-500"
                        }`}
                        style={{ height: `${heightPct}%` }}
                        title={`${format(parseISO(pt.start_date), "d MMM yyyy")}: ${pt.length_days} days${
                          pt.normal_range ? "" : " (outside 21–35d)"
                        }`}
                      />
                    </div>
                    <span className="text-[0.65rem] text-ink-400">{format(parseISO(pt.start_date), "MMM")}</span>
                  </div>
                );
              })}
            </div>
            <p className="mt-1.5 flex items-center gap-4 text-[0.7rem] text-ink-500">
              <span className="inline-flex items-center gap-1">
                <span className="size-2.5 rounded-sm bg-plum-600" aria-hidden /> 21–35 days
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="size-2.5 rounded-sm bg-amber-500" aria-hidden /> Outside 21–35 days
              </span>
            </p>
          </div>
        )}

        {symptomTrend.length > 0 && (
          <div>
            <p className="mb-2 text-xs font-semibold text-ink-500">Top logged symptoms (last 90 days)</p>
            <ul className="space-y-2">
              {symptomTrend.slice(0, 6).map((s) => {
                const widthPct = Math.max(8, Math.round((s.days / maxSymptom) * 100));
                const isComp = s.group === "complication";
                return (
                  <li key={s.symptom} className="space-y-1">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-medium text-ink-800">{s.label}</span>
                      <span className="text-ink-500">
                        {s.days} {s.days === 1 ? "day" : "days"}
                        {s.severe_days > 0 ? ` (${s.severe_days} severe)` : ""}
                      </span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-ivory-200">
                      <div
                        className={`h-full rounded-full ${isComp ? "bg-rose-500" : "bg-plum-500"}`}
                        style={{ width: `${widthPct}%` }}
                      />
                    </div>
                  </li>
                );
              })}
            </ul>
          </div>
        )}
      </div>
    </Card>
  );
}
