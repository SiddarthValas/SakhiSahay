import { Link } from "react-router-dom";
import { AlertTriangle, ExternalLink, Siren, Stethoscope } from "lucide-react";
import { cn } from "@/lib/cn";
import type { ComplicationAlert } from "@/lib/types";

export function ComplicationAlerts({ alerts, compact = false }: { alerts: ComplicationAlert[]; compact?: boolean }) {
  if (!alerts.length) return null;

  return (
    <div className="space-y-3" aria-label="Period and symptom complication alerts">
      {alerts.map((alert) => {
        const urgent = alert.severity === "urgent";
        return (
          <div
            key={alert.id}
            role={urgent ? "alert" : "status"}
            className={cn(
              "rounded-2xl border p-4",
              urgent
                ? "border-rose-300 bg-rose-50/90 text-rose-950"
                : "border-amber-200 bg-amber-50/80 text-amber-950",
            )}
          >
            <div className="flex items-start gap-3">
              <span
                className={cn(
                  "mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-xl",
                  urgent ? "bg-rose-600 text-white" : "bg-amber-200/80 text-amber-900",
                )}
              >
                {urgent ? <Siren className="size-4" aria-hidden /> : <AlertTriangle className="size-4" aria-hidden />}
              </span>
              <div className="min-w-0 flex-1 space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="text-sm font-semibold">{alert.title}</p>
                  <span
                    className={cn(
                      "rounded-full px-2 py-0.5 text-[0.68rem] font-semibold uppercase tracking-wide",
                      urgent ? "bg-rose-600 text-white" : "bg-amber-200 text-amber-900",
                    )}
                  >
                    {urgent ? "Urgent alert" : "Health alert"}
                  </span>
                </div>
                <p className="text-sm leading-relaxed opacity-90">{alert.message}</p>
                {!compact && <p className="text-xs font-medium">{alert.recommended_action}</p>}
                <div className="flex flex-wrap items-center gap-3 pt-1 text-xs font-medium">
                  <Link
                    to="/doctors"
                    className={cn(
                      "inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 transition-colors",
                      urgent
                        ? "bg-rose-700 text-white hover:bg-rose-800"
                        : "bg-white text-plum-800 ring-1 ring-amber-300 hover:bg-amber-100/60",
                    )}
                  >
                    <Stethoscope className="size-3.5" aria-hidden /> Doctor Connect
                  </Link>
                  <Link
                    to={`/assistant?q=${encodeURIComponent(alert.title)}`}
                    className="underline underline-offset-2 hover:opacity-80"
                  >
                    Ask SakhiSahay
                  </Link>
                  {alert.source_url && (
                    <a
                      href={alert.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 underline underline-offset-2 hover:opacity-80"
                    >
                      {alert.source_label ?? "Source"} <ExternalLink className="size-3" aria-hidden />
                    </a>
                  )}
                </div>
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
