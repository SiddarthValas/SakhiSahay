import { useSearchParams } from "react-router-dom";
import { AnemiaPage } from "@/features/anemia/AnemiaPage";
import { PcosPage } from "@/features/pcos/PcosPage";
import { cn } from "@/lib/cn";

const TABS = [
  { key: "eye", label: "Anaemia demo" },
  { key: "pcos", label: "PCOS self-check" },
] as const;

export function ChecksPage() {
  const [params, setParams] = useSearchParams();
  const tab = params.get("tab") === "pcos" ? "pcos" : "eye";
  return (
    <div>
      <div role="tablist" aria-label="Health checks" className="mb-6 inline-flex rounded-2xl border border-plum-200 bg-white p-1">
        {TABS.map((t) => (
          <button
            key={t.key}
            role="tab"
            aria-selected={tab === t.key}
            onClick={() => setParams({ tab: t.key })}
            className={cn("rounded-xl px-4 py-2 text-sm font-medium", tab === t.key ? "bg-plum-700 text-white" : "text-ink-700 hover:bg-plum-50")}
          >
            {t.label}
          </button>
        ))}
      </div>
      {tab === "pcos" ? <PcosPage /> : <AnemiaPage />}
    </div>
  );
}
