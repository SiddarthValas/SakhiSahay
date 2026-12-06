import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ClipboardList, ShieldCheck, Trash2 } from "lucide-react";
import { PageHeader } from "@/components/layout/PageHeader";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Notice } from "@/components/ui/Notice";
import { useAuth } from "@/features/auth/AuthContext";
import { api, ApiError } from "@/lib/api";
import { usePrivacy } from "@/lib/privacy";
import { adviceLanguage } from "@/lib/profile";
import type { AdviceLanguage, PcosCheckInput, PcosCheckResult, PcosZone } from "@/lib/types";

const ZONE: Record<PcosZone, { label: string; tone: "sage" | "amber" | "danger" }> = {
  low: { label: "Low likelihood", tone: "sage" },
  moderate: { label: "Some signs", tone: "amber" },
  high: { label: "See a gynaecologist", tone: "danger" },
};

type Sign = "weight_gain" | "hair_growth" | "skin_darkening" | "hair_loss" | "pimples";
const SIGNS: { key: Sign; label: string; help: string }[] = [
  { key: "hair_growth", label: "Extra hair on the face, chin, chest or belly", help: "More than other women in your family usually have" },
  { key: "skin_darkening", label: "Dark, velvety patches of skin", help: "Often on the neck, armpits or under the breasts" },
  { key: "weight_gain", label: "Weight gain that is hard to explain", help: "In the last year or so" },
  { key: "pimples", label: "Acne", help: "Especially along the jaw, chin or back" },
  { key: "hair_loss", label: "Thinning hair on the scalp", help: "A wider parting or less hair on top" },
];

const inputCls = "h-10 w-full rounded-xl border border-plum-200 bg-white px-3 text-sm";

function YesNo({ value, onChange, name }: { value: boolean | null; onChange: (v: boolean) => void; name: string }) {
  return (
    <div className="flex gap-2" role="radiogroup" aria-label={name}>
      {[true, false].map((v) => (
        <button
          key={String(v)}
          type="button"
          role="radio"
          aria-checked={value === v}
          onClick={() => onChange(v)}
          className={`h-9 rounded-xl border px-4 text-sm ${value === v ? "border-plum-700 bg-plum-700 text-white" : "border-plum-200 bg-white text-ink-700"}`}
        >
          {v ? "Yes" : "No"}
        </button>
      ))}
    </div>
  );
}

function ResultCard({ r }: { r: PcosCheckResult }) {
  return (
    <Card>
      <div className="flex flex-wrap gap-2">
        <Badge tone={ZONE[r.zone].tone}>{ZONE[r.zone].label}</Badge>
        <Badge tone="neutral">BMI {r.bmi}</Badge>
      </div>
      <ul className="mt-4 space-y-2 text-sm leading-relaxed text-ink-700">
        {r.advice.map((a) => (
          <li key={a}>{a}</li>
        ))}
      </ul>
      <details className="mt-5 rounded-2xl bg-ivory-100 px-4 py-3 text-sm text-ink-700">
        <summary className="cursor-pointer font-medium text-ink-900">Why this result</summary>
        <div className="mt-3 space-y-3">
          <p>
            Score {(r.probability * 100).toFixed(0)} / 100.{" "}
            {r.reasons.length ? <>Main signs: {r.reasons.join(", ")}.</> : "None of the main signs were reported."}
          </p>
          {r.filled_from_tracker.length > 0 && (
            <ul className="list-disc pl-5">
              {r.filled_from_tracker.map((f) => (
                <li key={f}>{f}</li>
              ))}
            </ul>
          )}
          {r.ultrasound_note && <p className="text-xs text-amber-800">{r.ultrasound_note}</p>}
          <p className="text-xs text-ink-400">{r.model_note}</p>
        </div>
      </details>
    </Card>
  );
}

export function PcosPage() {
  const qc = useQueryClient();
  const { authenticated } = useAuth();
  const anon = usePrivacy().anonymous || !authenticated;
  const prefill = useQuery({ queryKey: ["pcos-prefill"], queryFn: api.pcosPrefill, enabled: !anon });
  const history = useQuery({ queryKey: ["pcos-history"], queryFn: api.pcosHistory, enabled: !anon });
  const [age, setAge] = useState("");
  const [height, setHeight] = useState("");
  const [weight, setWeight] = useState("");
  const [irregular, setIrregular] = useState<boolean | null>(null);
  const [periodDays, setPeriodDays] = useState("");
  const [signs, setSigns] = useState<Record<Sign, boolean | null>>({
    weight_gain: null, hair_growth: null, skin_darkening: null, hair_loss: null, pimples: null,
  });
  const [fastFood, setFastFood] = useState<boolean | null>(null);
  const [exercise, setExercise] = useState<boolean | null>(null);
  const [useTracker, setUseTracker] = useState(true);
  const [save, setSave] = useState(false);
  const [language, setLanguage] = useState<AdviceLanguage>(adviceLanguage);
  const [follL, setFollL] = useState("");
  const [follR, setFollR] = useState("");
  const [gynAge, setGynAge] = useState("");
  const follOk = (v: string) => v !== "" && Number.isInteger(Number(v)) && Number(v) >= 0 && Number(v) <= 60;
  const hasUltrasound = follOk(follL) && follOk(follR);
  const ultrasoundHalf = (follL !== "" || follR !== "") && !hasUltrasound;

  const trackerIrregular = useTracker && !anon ? prefill.data?.irregular_cycles ?? null : null;
  const trackerPeriod = useTracker && !anon ? prefill.data?.period_days ?? null : null;

  const ready =
    Number(age) > 0 && Number(height) > 0 && Number(weight) > 0 &&
    (trackerIrregular !== null || irregular !== null) &&
    (trackerPeriod !== null || Number(periodDays) >= 0 && periodDays !== "") &&
    Object.values(signs).every((v) => v !== null) && fastFood !== null && exercise !== null && !ultrasoundHalf;

  const check = useMutation({
    mutationFn: () => {
      const body: PcosCheckInput = {
        age: Number(age),
        height_cm: Number(height),
        weight_kg: Number(weight),
        irregular_cycles: trackerIrregular === null ? irregular : null,
        period_days: trackerPeriod === null ? Number(periodDays) : null,
        weight_gain: !!signs.weight_gain,
        hair_growth: !!signs.hair_growth,
        skin_darkening: !!signs.skin_darkening,
        hair_loss: !!signs.hair_loss,
        pimples: !!signs.pimples,
        fast_food: !!fastFood,
        regular_exercise: !!exercise,
        follicles_left: hasUltrasound ? Number(follL) : null,
        follicles_right: hasUltrasound ? Number(follR) : null,
        years_since_first_period: hasUltrasound && gynAge !== "" && Number.isFinite(Number(gynAge)) ? Number(gynAge) : null,
        use_tracker: useTracker && !anon,
        save_result: save && !anon,
        language,
      };
      return api.pcosCheck(body);
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["pcos-history"] }),
  });
  const clear = useMutation({ mutationFn: api.pcosClearHistory, onSuccess: () => qc.invalidateQueries({ queryKey: ["pcos-history"] }) });

  return (
    <div>
      <PageHeader
        eyebrow="Screen · questionnaire"
        title="PCOS self-check"
        description="PCOS is common and often missed for years. Answer a few questions; your period tracker fills in what it already knows."
      />
      <Notice tone="advisory" title="A screening hint, not a diagnosis">
        Only a doctor can diagnose PCOS. This check tells you whether it is worth asking about it.
      </Notice>

      <div className="mt-6 grid gap-6 lg:grid-cols-[1.2fr_1fr]">
        <Card>
          <h2 className="flex items-center gap-2 font-sans text-base font-semibold text-ink-900">
            <ClipboardList className="size-5 text-plum-700" aria-hidden /> About you
          </h2>
          <div className="mt-3 grid grid-cols-3 gap-3 text-sm">
            <label className="grid gap-1"><span className="font-medium text-ink-700">Age</span>
              <input className={inputCls} inputMode="numeric" value={age} onChange={(e) => setAge(e.target.value)} placeholder="years" /></label>
            <label className="grid gap-1"><span className="font-medium text-ink-700">Height</span>
              <input className={inputCls} inputMode="decimal" value={height} onChange={(e) => setHeight(e.target.value)} placeholder="cm" /></label>
            <label className="grid gap-1"><span className="font-medium text-ink-700">Weight</span>
              <input className={inputCls} inputMode="decimal" value={weight} onChange={(e) => setWeight(e.target.value)} placeholder="kg" /></label>
          </div>

          <h3 className="mt-6 text-sm font-semibold text-ink-900">Your periods</h3>
          <div className="mt-2 space-y-3 text-sm text-ink-700">
            {trackerIrregular !== null ? (
              <p className="rounded-xl bg-plum-50 px-3 py-2">{prefill.data?.irregular_evidence}</p>
            ) : (
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span>Are your cycles irregular (shorter than 21 or longer than 35 days, or unpredictable)?</span>
                <YesNo name="Irregular cycles" value={irregular} onChange={setIrregular} />
              </div>
            )}
            {trackerPeriod !== null ? (
              <p className="rounded-xl bg-plum-50 px-3 py-2">{prefill.data?.period_evidence}</p>
            ) : (
              <label className="flex flex-wrap items-center justify-between gap-2">
                <span>How many days does your period usually last?</span>
                <input className={`${inputCls} w-24`} inputMode="numeric" value={periodDays} onChange={(e) => setPeriodDays(e.target.value)} placeholder="days" />
              </label>
            )}
          </div>

          <h3 className="mt-6 text-sm font-semibold text-ink-900">Do you have any of these?</h3>
          <ul className="mt-2 divide-y divide-plum-100">
            {SIGNS.map((s) => (
              <li key={s.key} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                <span className="text-sm text-ink-700">
                  {s.label}
                  <span className="block text-xs text-ink-400">{s.help}</span>
                </span>
                <YesNo name={s.label} value={signs[s.key]} onChange={(v) => setSigns({ ...signs, [s.key]: v })} />
              </li>
            ))}
          </ul>

          <h3 className="mt-6 text-sm font-semibold text-ink-900">Daily life</h3>
          <div className="mt-2 space-y-2 text-sm text-ink-700">
            <div className="flex flex-wrap items-center justify-between gap-2"><span>Fast food several times a week?</span><YesNo name="Fast food" value={fastFood} onChange={setFastFood} /></div>
            <div className="flex flex-wrap items-center justify-between gap-2"><span>Exercise regularly?</span><YesNo name="Exercise" value={exercise} onChange={setExercise} /></div>
          </div>

          <details className="mt-6 rounded-xl border border-plum-100 p-3 text-sm text-ink-700" open={follL !== "" || follR !== ""}>
            <summary className="cursor-pointer font-semibold text-ink-900">Have a pelvic ultrasound report? (optional)</summary>
            <p className="mt-2 text-xs text-ink-500">
              Enter the number of follicles it lists for each ovary. In testing this made the check agree with the hospitals'
              diagnosis much more often. Leave both empty if you do not have a report.
            </p>
            <div className="mt-3 grid grid-cols-2 gap-3">
              <label className="grid gap-1"><span className="font-medium">Left ovary</span>
                <input className={inputCls} inputMode="numeric" value={follL} onChange={(e) => setFollL(e.target.value)} placeholder="follicles" /></label>
              <label className="grid gap-1"><span className="font-medium">Right ovary</span>
                <input className={inputCls} inputMode="numeric" value={follR} onChange={(e) => setFollR(e.target.value)} placeholder="follicles" /></label>
            </div>
            <label className="mt-3 grid gap-1"><span className="font-medium">Years since your first period (optional)</span>
              <input className={`${inputCls} w-28`} inputMode="numeric" value={gynAge} onChange={(e) => setGynAge(e.target.value)} placeholder="years" /></label>
            <p className="mt-1 text-xs text-ink-500">Within 8 years of a first period, follicle counts are not used (2023 PCOS guideline).</p>
            {ultrasoundHalf && <p className="mt-2 text-xs text-amber-800">Enter a whole number (0-60) for both ovaries, or clear both.</p>}
          </details>
        </Card>

        <div className="space-y-6">
          <Card>
            <h2 className="font-sans text-base font-semibold text-ink-900">Check</h2>
            <div className="mt-3 grid gap-3 text-sm text-ink-700">
              <label className="grid gap-1">
                <span className="font-medium">Advice language</span>
                <select className={inputCls} value={language} onChange={(e) => setLanguage(e.target.value as AdviceLanguage)}>
                  <option value="en">English</option>
                  <option value="hi">हिन्दी</option>
                  <option value="hinglish">Hinglish</option>
                </select>
              </label>
              <label className="flex items-center gap-2"><input type="checkbox" checked={useTracker && !anon} disabled={anon} onChange={(e) => setUseTracker(e.target.checked)} /> Use my period records</label>
              <label className="flex items-center gap-2"><input type="checkbox" checked={save && !anon} disabled={anon} onChange={(e) => setSave(e.target.checked)} /> Save the result (never my answers)</label>
            </div>
            <Button className="mt-4 w-full" disabled={!ready} loading={check.isPending} onClick={() => check.mutate()}>
              {ready ? "Check" : "Answer every question first"}
            </Button>
            <p className="mt-2 flex items-center gap-1.5 text-xs text-ink-400">
              <ShieldCheck className="size-3.5" aria-hidden /> Your answers are used for this check only and are not stored.
            </p>
          </Card>
          {check.isError && (
            <Notice tone="advisory" title="Please check your answers">
              {check.error instanceof ApiError ? check.error.message : "Something went wrong."}
            </Notice>
          )}
          {check.data && <ResultCard r={check.data} />}
          {!anon && (
          <Card>
            <div className="flex items-center justify-between">
              <h2 className="font-sans text-base font-semibold text-ink-900">Past checks</h2>
              {!!history.data?.length && (
                <Button variant="ghost" size="sm" loading={clear.isPending} onClick={() => clear.mutate()}>
                  <Trash2 className="size-4" aria-hidden /> Clear
                </Button>
              )}
            </div>
            {history.data?.length ? (
              <ul className="mt-3 divide-y divide-plum-100 text-sm">
                {history.data.map((h) => (
                  <li key={h.id} className="flex items-center justify-between py-2">
                    <span className="text-ink-700">{new Date(h.created_at).toLocaleDateString()}</span>
                    <Badge tone={ZONE[h.zone].tone}>{ZONE[h.zone].label}</Badge>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-2 text-sm text-ink-500">No saved checks yet.</p>
            )}
          </Card>
          )}
        </div>
      </div>
    </div>
  );
}
