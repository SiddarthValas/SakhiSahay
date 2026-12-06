import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Baby, Info, Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { api } from "@/lib/api";
import { fmtDate } from "@/lib/dates";
import type { FertileWindow } from "@/lib/types";

const STATUS_BADGE: Record<FertileWindow["status"], { label: string; tone: "sage" | "plum" | "lavender" | "neutral" }> = {
  active: { label: "Fertile window active", tone: "sage" },
  confirmed_lh: { label: "LH surge logged", tone: "plum" },
  upcoming: { label: "Upcoming", tone: "lavender" },
  passed: { label: "Passed this cycle", tone: "neutral" },
};

export function FertileWindowCard({
  fertileWindow,
  planningPregnancy,
  onLogOvulationTest,
}: {
  fertileWindow: FertileWindow | null | undefined;
  planningPregnancy: boolean;
  onLogOvulationTest?: () => void;
}) {
  const qc = useQueryClient();
  const togglePlanning = useMutation({
    mutationFn: (next: boolean) => api.updateNotificationPreferences({ planning_pregnancy: next }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["insights"] });
      qc.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  const badge = fertileWindow ? STATUS_BADGE[fertileWindow.status] : null;

  return (
    <div className="rounded-2xl border border-sage-200 bg-sage-50/70 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="flex items-center gap-2 text-xs font-semibold text-sage-700">
          <Baby className="size-4" aria-hidden /> Ovulation &amp; pregnancy planning
        </p>
        <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-medium text-ink-700">
          <input
            type="checkbox"
            checked={planningPregnancy}
            disabled={togglePlanning.isPending}
            onChange={(e) => togglePlanning.mutate(e.target.checked)}
            className="size-4 rounded border-sage-400 accent-sage-700"
          />
          Planning pregnancy
        </label>
      </div>

      {!fertileWindow ? (
        <p className="mt-2 text-sm text-ink-600">
          Log your last period start date to see a dynamic ovulation and fertile-window estimate tailored to your cycle length.
        </p>
      ) : (
        <>
          <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
            <p className="font-display text-xl font-semibold text-ink-900">
              {fmtDate(fertileWindow.window_start, "d MMM")} – {fmtDate(fertileWindow.window_end, "d MMM")}
            </p>
            {badge && <Badge tone={badge.tone}>{badge.label}</Badge>}
          </div>
          <p className="mt-1 text-sm text-ink-700">
            Estimated ovulation around <span className="font-semibold">{fmtDate(fertileWindow.estimated_ovulation, "d MMM")}</span>{" "}
            (cycle day {fertileWindow.estimated_ovulation_day}, fertile days {fertileWindow.cycle_day_start}–{fertileWindow.cycle_day_end}).
          </p>
          <p className="mt-2 text-sm text-ink-700">{fertileWindow.planning_note}</p>

          {planningPregnancy && fertileWindow.prompt_lh_test && onLogOvulationTest && (
            <button
              type="button"
              onClick={onLogOvulationTest}
              className="mt-3 inline-flex items-center gap-1.5 rounded-xl bg-sage-700 px-3.5 py-2 text-xs font-semibold text-white hover:bg-sage-800"
            >
              <Sparkles className="size-3.5" aria-hidden /> Log a positive ovulation (LH) test
            </button>
          )}

          <details className="mt-3 text-xs text-ink-500">
            <summary className="flex cursor-pointer items-center gap-1 font-medium text-ink-700">
              <Info className="size-3.5" aria-hidden /> How this adapts to your cycle
            </summary>
            <p className="mt-1.5 leading-relaxed">{fertileWindow.basis}</p>
            <p className="mt-1.5 leading-relaxed">{fertileWindow.disclaimer}</p>
          </details>
        </>
      )}
    </div>
  );
}
