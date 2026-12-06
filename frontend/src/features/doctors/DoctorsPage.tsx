import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery } from "@tanstack/react-query";
import { ArrowRight, ExternalLink, FileText, LockKeyhole, MapPin, PhoneCall, Pill, Printer, Stethoscope, Video } from "lucide-react";
import { PageHeader } from "@/components/layout/PageHeader";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { useAuth } from "@/features/auth/AuthContext";
import { api } from "@/lib/api";
import { usePrivacy } from "@/lib/privacy";
import { GhostMark } from "@/components/privacy/Ghost";
import type { Specialty, SummaryInput } from "@/lib/types";
import { VisitSummaryView } from "./VisitSummaryView";

const inputCls = "h-10 w-full rounded-xl border border-plum-200 bg-white px-3 text-sm";
const ICON = { esanjeevani: Video, practo: ExternalLink, maps: MapPin } as const;

export function DoctorsPage() {
  const { anonymous, setAnonymous } = usePrivacy();
  const { authenticated } = useAuth();
  const canUsePersonal = authenticated && !anonymous;

  const [months, setMonths] = useState(6);
  const [incCycles, setIncCycles] = useState(true);
  const [incSymptoms, setIncSymptoms] = useState(true);
  const [incMood, setIncMood] = useState(true);
  const [incChecks, setIncChecks] = useState(true);
  const [reason, setReason] = useState("");
  const [questions, setQuestions] = useState("");
  const [city, setCity] = useState("");
  const [specialty, setSpecialty] = useState<Specialty | null>(null);

  const selection: SummaryInput = {
    months,
    include_cycles: incCycles,
    include_symptoms: incSymptoms,
    include_mood_symptoms: incSymptoms && incMood,
    include_checks: incChecks,
    reason: reason || null,
    questions: questions.split("\n").map((q) => q.trim()).filter(Boolean).slice(0, 10),
  };
  const summary = useMutation({ mutationFn: api.visitSummary });
  const preview = canUsePersonal && JSON.stringify(selection) === JSON.stringify(summary.variables)
    ? summary.data : undefined;
  const chosenSpecialty: Specialty = specialty ?? preview?.suggested_specialist ?? "gynecologist";
  const options = useQuery({
    queryKey: ["doctor-options", city.trim(), chosenSpecialty],
    queryFn: () => api.doctorOptions(city.trim(), chosenSpecialty),
  });
  const helplines = useQuery({ queryKey: ["helplines"], queryFn: api.helplines });

  return (
    <div className="space-y-6">
      <div className="print:hidden">
        <PageHeader
          eyebrow="Consult"
          title="Doctor Connect"
          description="Prepare a one-page summary from your records, connect with a doctor on eSanjeevani or nearby, and keep emergency helplines handy."
        />
      </div>

      {/* Generated visit summary appears full-width at the top when created */}
      {preview && (
        <div className="space-y-3">
          <div className="flex items-center justify-between gap-3 print:hidden">
            <p className="text-sm font-medium text-ink-600">Your one-page visit summary is ready to print or save as PDF.</p>
            <Button variant="secondary" onClick={() => window.print()}>
              <Printer className="size-4" aria-hidden /> Print or save as PDF
            </Button>
          </div>
          <VisitSummaryView s={preview} />
        </div>
      )}

      {/* Balanced 2-column layout: Summary + Helplines on left, Talk to a doctor + Medicines shortcut on right */}
      <div className="grid items-start gap-6 lg:grid-cols-2 print:hidden">
        <div className="space-y-6">
          {!authenticated ? (
            <Card className="text-center">
              <LockKeyhole className="mx-auto size-10 text-plum-500" aria-hidden />
              <h2 className="mt-3 font-sans text-base font-semibold text-ink-900">Log in to prepare a visit summary</h2>
              <p className="mx-auto mt-1 max-w-[40ch] text-sm text-ink-500">
                Visit summaries are generated from your saved cycle and symptom logs. You can still browse doctors and helplines without logging in.
              </p>
              <div className="mt-4 flex justify-center gap-2">
                <Link to="/login" className="inline-flex h-10 items-center rounded-xl bg-plum-700 px-4 text-sm font-semibold text-white hover:bg-plum-800">Log in</Link>
                <Link to="/signup" className="inline-flex h-10 items-center rounded-xl border border-plum-200 px-4 text-sm font-semibold text-plum-800 hover:bg-plum-50">Sign up</Link>
              </div>
            </Card>
          ) : anonymous ? (
            <Card className="text-center">
              <GhostMark className="mx-auto size-12 text-plum-400" />
              <h2 className="mt-3 font-sans text-base font-semibold text-ink-900">Visit summary is off in anonymous mode</h2>
              <p className="mx-auto mt-1 max-w-[40ch] text-sm text-ink-500">It is built from your saved records. Turn off anonymous mode to generate one.</p>
              <Button variant="secondary" className="mt-4" onClick={() => setAnonymous(false)}>Turn off anonymous mode</Button>
            </Card>
          ) : (
            <Card>
              <h2 className="flex items-center gap-2 font-sans text-base font-semibold text-ink-900">
                <FileText className="size-5 text-plum-700" aria-hidden /> 1. Prepare your visit summary
              </h2>
              <div className="mt-4 grid gap-3.5 text-sm text-ink-700">
                <label className="grid gap-1">
                  <span className="font-medium">Time covered</span>
                  <select className={inputCls} value={months} onChange={(e) => setMonths(Number(e.target.value))}>
                    {[3, 6, 12].map((m) => (
                      <option key={m} value={m}>Last {m} months</option>
                    ))}
                  </select>
                </label>
                <fieldset className="grid gap-1.5">
                  <legend className="mb-1 font-medium">Include</legend>
                  <label className="flex items-center gap-2"><input type="checkbox" checked={incCycles} onChange={(e) => setIncCycles(e.target.checked)} /> Periods and cycles</label>
                  <label className="flex items-center gap-2"><input type="checkbox" checked={incSymptoms} onChange={(e) => setIncSymptoms(e.target.checked)} /> Symptoms</label>
                  <label className="ml-6 flex items-center gap-2"><input type="checkbox" disabled={!incSymptoms} checked={incMood} onChange={(e) => setIncMood(e.target.checked)} /> Include mood symptoms</label>
                  <label className="flex items-center gap-2"><input type="checkbox" checked={incChecks} onChange={(e) => setIncChecks(e.target.checked)} /> PCOS check results</label>
                </fieldset>
                <label className="grid gap-1">
                  <span className="font-medium">Why are you visiting? (optional)</span>
                  <input className={inputCls} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="e.g. periods have become very heavy" />
                </label>
                <label className="grid gap-1">
                  <span className="font-medium">Questions for the doctor (one per line, optional)</span>
                  <textarea className="min-h-20 rounded-xl border border-plum-200 bg-white px-3 py-2 text-sm" value={questions} onChange={(e) => setQuestions(e.target.value)} />
                </label>
              </div>
              <Button className="mt-4 w-full" loading={summary.isPending} onClick={() => summary.mutate(selection)}>
                {preview ? "Update summary" : "Create summary"}
              </Button>
              <p className="mt-2 text-xs text-ink-400">Built on demand from your records and never stored.</p>
            </Card>
          )}

          <Card>
            <h2 className="flex items-center gap-2 font-sans text-base font-semibold text-ink-900">
              <PhoneCall className="size-5 text-plum-700" aria-hidden /> Helplines (India)
            </h2>
            <ul className="mt-3 divide-y divide-plum-100 text-sm">
              {helplines.data?.map((h) => (
                <li key={h.number} className="flex items-start gap-3 py-2.5">
                  <a href={`tel:${h.number}`} className="w-16 shrink-0 font-display text-lg font-semibold text-plum-800 hover:underline">{h.number}</a>
                  <span>
                    <span className="font-medium text-ink-900">{h.name}</span>
                    <span className="block text-xs text-ink-500">{h.when}</span>
                  </span>
                </li>
              ))}
            </ul>
          </Card>
        </div>

        <div className="space-y-6">
          <Card>
            <h2 className="flex items-center gap-2 font-sans text-base font-semibold text-ink-900">
              <Stethoscope className="size-5 text-plum-700" aria-hidden /> 2. Talk to a doctor
            </h2>
            <div className="mt-4 grid grid-cols-1 gap-3 text-sm sm:grid-cols-2">
              <label className="grid gap-1">
                <span className="font-medium text-ink-700">Your city or town</span>
                <input className={inputCls} value={city} onChange={(e) => setCity(e.target.value)} placeholder="e.g. Dehradun" />
              </label>
              <label className="grid gap-1">
                <span className="font-medium text-ink-700">Doctor</span>
                <select className={inputCls} value={chosenSpecialty} onChange={(e) => setSpecialty(e.target.value as Specialty)}>
                  <option value="gynecologist">Gynaecologist</option>
                  <option value="general-physician">General physician</option>
                </select>
              </label>
            </div>
            {preview && !specialty && <p className="mt-2 text-xs text-ink-500">Suggested from your summary: {preview.specialist_reason}</p>}
            <ul className="mt-4 space-y-3">
              {options.data?.options.map((o) => {
                const Icon = ICON[o.id as keyof typeof ICON] ?? ExternalLink;
                return (
                  <li key={o.id} className="spotlight rounded-2xl border border-plum-100 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <a href={o.url} target="_blank" rel="noopener noreferrer" className="flex items-center gap-2 font-medium text-plum-800 hover:underline">
                        <Icon className="size-4 shrink-0" aria-hidden /> {o.name}
                      </a>
                      <Badge tone={o.cost === "Free" ? "sage" : "neutral"}>{o.cost}</Badge>
                    </div>
                    <p className="mt-1.5 text-xs text-ink-500">{o.note}</p>
                    <details className="mt-2.5 text-xs text-ink-600">
                      <summary className="cursor-pointer font-medium text-plum-700">How to book</summary>
                      <ol className="mt-1.5 list-decimal space-y-1 pl-5 text-sm text-ink-700">
                        {o.how.map((h) => (
                          <li key={h}>{h}</li>
                        ))}
                      </ol>
                    </details>
                  </li>
                );
              })}
            </ul>
            {!city.trim() && <p className="mt-3 text-xs text-ink-500">Enter your city above to also see Practo and nearby clinics.</p>}
            {options.data && <p className="mt-2 text-xs text-ink-400">{options.data.notice}</p>}

            <div className="mt-5 flex items-center justify-between gap-3 border-t border-ivory-200 pt-4 text-sm">
              <span className="flex items-center gap-2 text-ink-600">
                <Pill className="size-4 shrink-0 text-plum-700" aria-hidden />
                Looking for prescribed generics or Re 1 pads?
              </span>
              <Link to="/medicines" className="inline-flex shrink-0 items-center gap-1 font-semibold text-plum-700 hover:underline">
                Medicines <ArrowRight className="size-3.5" aria-hidden />
              </Link>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
