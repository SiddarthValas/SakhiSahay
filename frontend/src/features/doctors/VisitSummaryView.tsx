import { fmtDate } from "@/lib/dates";
import { loadAttachedNote } from "@/lib/profile";
import type { VisitSummary } from "@/lib/types";

const SPECIALIST = { gynecologist: "Gynaecologist", "general-physician": "General physician" } as const;

function Row({ label, value }: { label: string; value: string | number | null | undefined }) {
  return (
    <div className="flex justify-between gap-4 border-b border-ivory-300 py-1.5 text-sm">
      <dt className="text-ink-500">{label}</dt>
      <dd className="text-right font-medium text-ink-900">{value ?? "-"}</dd>
    </div>
  );
}

type RecordedPeriod = NonNullable<VisitSummary["cycles"]>["periods"][number];

function FlowComparison({ periods }: { periods: RecordedPeriod[] }) {
  // The API orders the selected periods newest first. Keep missing flow entries
  // in their original groups so that earlier records cannot silently fill gaps.
  if (periods.length < 6) return null;
  const groups = [periods.slice(3, 6), periods.slice(0, 3)];
  if (groups.some(group => group.filter(p => p.flow != null).length < 2)) return null;
  return (
    <section className="mt-4 break-inside-avoid">
      <h4 className="font-semibold text-ink-900">Heavy flow across my last six logged periods</h4>
      <dl className="mt-1">
        {groups.map(group => {
          const recorded = group.filter(p => p.flow != null);
          return <Row key={group[0].start}
            label={fmtDate(group[2].start) + " – " + fmtDate(group[0].start)}
            value={group.filter(p => p.flow === "heavy").length + " of " + recorded.length + " with flow recorded"} />;
        })}
      </dl>
    </section>
  );
}

export function VisitSummaryView({ s, includeNote = true }: { s: VisitSummary; includeNote?: boolean }) {
  const c = s.cycles;
  const note = includeNote ? loadAttachedNote() : null;
  return (
    <article className="rounded-2xl border border-ivory-300 bg-white p-6 text-ink-900 print:rounded-none print:border-0 print:p-0">
      <header className="border-b-2 border-plum-700 pb-3">
        <p className="text-xs font-semibold text-plum-600">SakhiSahay · visit summary</p>
        <h2 className="mt-1 font-display text-2xl font-semibold">Summary for my doctor</h2>
        <p className="text-sm text-ink-500">
          Covers {fmtDate(s.covers_from)} to {fmtDate(s.covers_to)} · prepared {fmtDate(s.generated_on)} · suggested:{" "}
          {SPECIALIST[s.suggested_specialist]}
        </p>
      </header>

      {(s.reason || s.questions.length > 0) && (
        <section className="mt-5">
          <h3 className="text-sm font-semibold text-ink-500">Why I am visiting</h3>
          {s.reason && <p className="mt-1 text-sm">{s.reason}</p>}
          {s.questions.length > 0 && (
            <ol className="mt-2 list-decimal space-y-0.5 pl-5 text-sm">
              {s.questions.map((q) => (
                <li key={q}>{q}</li>
              ))}
            </ol>
          )}
        </section>
      )}

      {note && (
        <section className="mt-5">
          <h3 className="text-sm font-semibold text-ink-500">In my own words</h3>
          <p className="mt-1 whitespace-pre-wrap text-sm [overflow-wrap:anywhere]">{note.text}</p>
          <p className="mt-1 text-xs text-ink-400">Written by me in SakhiSahay on {fmtDate(note.saved.slice(0, 10))}.</p>
        </section>
      )}

      <section className="mt-5">
        <h3 className="text-sm font-semibold text-ink-500">Worth discussing</h3>
        {s.flags.length ? (
          <ul className="mt-1 space-y-1.5 text-sm">
            {s.flags.map((f) => (
              <li key={f.text}>
                <span className="font-medium">{f.text}</span>
                <span className="block text-xs text-ink-500">{f.basis}</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-1 text-sm text-ink-500">Nothing in the records crosses a standard threshold.</p>
        )}
      </section>

      {c && (
        <section className="mt-5 break-inside-avoid">
          <h3 className="text-sm font-semibold text-ink-500">Periods and cycles</h3>
          <dl className="mt-1 grid gap-x-8 sm:grid-cols-2">
            <Row label="Periods logged" value={c.periods_logged} />
            <Row label="Last period started" value={c.last_period_start ? fmtDate(c.last_period_start) : null} />
            <Row label="Typical cycle (median)" value={c.median_cycle_length ? `${c.median_cycle_length} days` : null} />
            <Row label="Shortest / longest cycle" value={c.shortest_cycle ? `${c.shortest_cycle} / ${c.longest_cycle} days` : null} />
            <Row label="Cycles outside 21-35 days" value={c.cycles_outside_21_35} />
            <Row label="Average / longest period" value={c.average_period_days ? `${c.average_period_days} / ${c.longest_period_days} days` : null} />
            <Row label="Periods with heavy flow" value={c.heavy_flow_periods} />
            <Row
              label="Next period (predicted)"
              value={c.prediction ? `${fmtDate(c.prediction.predicted_start, "d MMM")} (range ${fmtDate(c.prediction.window_start, "d MMM")}-${fmtDate(c.prediction.window_end, "d MMM")})` : null}
            />
          </dl>
          <FlowComparison periods={c.periods} />
          {c.periods.length > 0 && (
            <table className="mt-3 w-full text-left text-sm">
              <thead className="text-xs text-ink-500">
                <tr>
                  <th className="py-1">Started</th>
                  <th>Days</th>
                  <th>Flow</th>
                  <th>Cycle length</th>
                </tr>
              </thead>
              <tbody>
                {c.periods.map((p) => (
                  <tr key={p.start} className="border-t border-ivory-300">
                    <td className="py-1">{fmtDate(p.start)}</td>
                    <td>{p.days ?? "ongoing"}</td>
                    <td className="capitalize">{p.flow ?? "-"}</td>
                    <td>{p.cycle_length ? `${p.cycle_length} days` : "-"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      )}

      {s.symptoms && (
        <section className="mt-5 break-inside-avoid">
          <h3 className="text-sm font-semibold text-ink-500">Symptoms logged</h3>
          {s.symptoms.length ? (
            <table className="mt-1 w-full text-left text-sm">
              <thead className="text-xs text-ink-500">
                <tr>
                  <th className="py-1">Symptom</th>
                  <th>Days logged</th>
                  <th>Worst severity (1-3)</th>
                </tr>
              </thead>
              <tbody>
                {s.symptoms.map((r) => (
                  <tr key={r.symptom} className="border-t border-ivory-300">
                    <td className="py-1">{r.symptom}</td>
                    <td>{r.days}</td>
                    <td>{r.max_severity ?? "-"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="mt-1 text-sm text-ink-500">None in this period.</p>
          )}
        </section>
      )}

      {s.checks && (
        <section className="mt-5 break-inside-avoid">
          <h3 className="text-sm font-semibold text-ink-500">Screening checks</h3>
          {s.checks.length ? (
            <ul className="mt-1 space-y-1 text-sm">
              {s.checks.map((k) => (
                <li key={k.check}>
                  <span className="font-medium">{k.check}</span> ({fmtDate(k.date)}): {k.result}
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-1 text-sm text-ink-500">No checks in this period.</p>
          )}
        </section>
      )}

      <footer className="mt-6 border-t border-ivory-300 pt-3 text-xs leading-relaxed text-ink-500">{s.note}</footer>
    </article>
  );
}
