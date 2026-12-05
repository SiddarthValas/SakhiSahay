import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { PageHeader } from "@/components/layout/PageHeader";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Notice } from "@/components/ui/Notice";
import { api, ApiError } from "@/lib/api";
import { usePrivacy } from "@/lib/privacy";
import type { AnemiaDemoSample, AnemiaOutcome } from "@/lib/types";

const SAMPLES = { redder: "Redder sample", paler: "Paler sample" } as const;
const HISTORY_LABEL: Record<AnemiaOutcome, string> = {
  no_clear_signs: "Previous low score",
  consider_test: "Previous intermediate score",
  get_tested: "Previous elevated score",
};

export function AnemiaPage() {
  const queryClient = useQueryClient();
  const { anonymous } = usePrivacy();
  const [sample, setSample] = useState<AnemiaDemoSample>("redder");
  const demo = useMutation({ mutationFn: api.anemiaDemo });
  const history = useQuery({ queryKey: ["anemia-history"], queryFn: api.anemiaHistory, enabled: !anonymous });
  const clear = useMutation({
    mutationFn: api.anemiaClearHistory,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["anemia-history"] }),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Research"
        title="Anaemia eye-check demo"
        description="Compare how the research model scores two built-in colour samples."
      />
      <Notice tone="advisory" title="Sample demonstration">
        The prototype was studied on controlled photos. The sample scores illustrate model behaviour and cannot assess your health.
      </Notice>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <label htmlFor="anemia-demo-sample" className="block text-sm font-medium text-ink-900">Synthetic sample</label>
          <select
            id="anemia-demo-sample"
            value={sample}
            disabled={demo.isPending}
            onChange={(event) => {
              demo.reset();
              setSample(event.target.value as AnemiaDemoSample);
            }}
            className="mt-2 w-full rounded-xl border border-ivory-300 bg-white px-3 py-2 text-sm text-ink-900"
          >
            {Object.entries(SAMPLES).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
          <div aria-hidden className="mt-4 grid h-28 place-items-center rounded-xl bg-[#ebe1dc]">
            <div className={sample === "redder" ? "h-10 w-3/4 rounded-[50%] bg-[#be4650]" : "h-10 w-3/4 rounded-[50%] bg-[#d7aaa5]"} />
          </div>
          <Button className="mt-4" loading={demo.isPending} onClick={() => demo.mutate(sample)}>Run sample</Button>
        </Card>
        {demo.isError && (
          <Notice tone="advisory" title="Sample unavailable">
            {demo.error instanceof ApiError ? demo.error.message : "Could not run the demo. Please try again."}
          </Notice>
        )}
        {demo.data && (
          <Card>
            <h2 className="text-base font-semibold text-ink-900">{SAMPLES[demo.data.sample]} result</h2>
            <p className="mt-2 text-sm text-ink-700">
              Model score <strong>{Math.round(demo.data.probability * 100)} / 100</strong>
            </p>
            <h3 className="mt-4 text-sm font-medium text-ink-900">Largest feature contributions</h3>
            <ul className="mt-1 space-y-1 text-sm text-ink-700">
              {demo.data.photo_factors.map((factor) => (
                <li key={factor.feature}>{factor.feature} ({factor.contribution > 0 ? "+" : ""}{factor.contribution.toFixed(2)})</li>
              ))}
            </ul>
          </Card>
        )}
      </div>
      {!anonymous && !!history.data?.length && (
        <Card>
          <div className="flex items-center justify-between gap-3">
            <h2 className="text-base font-semibold text-ink-900">Previously saved checks</h2>
            <Button variant="ghost" size="sm" loading={clear.isPending} onClick={() => clear.mutate()}>
              <Trash2 className="size-4" aria-hidden /> Clear
            </Button>
          </div>
          <p className="mt-2 text-sm text-ink-600">These are historical research results. A low score could occur even when anaemia was present.</p>
          <ul className="mt-3 divide-y divide-plum-100 text-sm">
            {history.data.map((entry) => (
              <li key={entry.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <span>{new Date(entry.created_at).toLocaleDateString()}</span>
                <Badge tone="neutral">{HISTORY_LABEL[entry.outcome]}</Badge>
              </li>
            ))}
          </ul>
          {clear.isError && <p role="alert" className="text-sm text-danger-600">Could not clear the saved results. Please try again.</p>}
        </Card>
      )}
    </div>
  );
}
