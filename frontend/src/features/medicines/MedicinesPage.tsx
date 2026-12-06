import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AlertCircle, ChevronDown, ExternalLink, MapPin, PhoneCall, Pill, Search } from "lucide-react";
import { PageHeader } from "@/components/layout/PageHeader";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { api } from "@/lib/api";

const inputCls = "h-11 w-full rounded-xl border border-plum-200 bg-white px-3 text-sm text-ink-900";

export function MedicinesPage() {
  const [text, setText] = useState("");
  const [city, setCity] = useState("");
  const [q, setQ] = useState("");

  useEffect(() => {
    const t = setTimeout(() => setQ(text.trim()), 250);
    return () => clearTimeout(t);
  }, [text]);

  const res = useQuery({
    queryKey: ["jan-aushadhi", q, city.trim()],
    queryFn: () => api.janAushadhi(q, city.trim()),
  });
  const d = res.data;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Save · Jan Aushadhi"
        title="Medicines & affordable pads"
        description="Check whether a medicine your doctor prescribed is on the Government of India Jan Aushadhi generic list and find the nearest Kendra."
      />

      <Card>
        <div className="grid gap-3 sm:grid-cols-[1.5fr_1fr]">
          <label className="grid gap-1">
            <span className="text-xs font-semibold text-ink-600">Prescribed medicine (generic / salt name)</span>
            <span className="relative block">
              <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-ink-400" aria-hidden />
              <input
                className={`${inputCls} pl-9`}
                value={text}
                maxLength={80}
                onChange={(e) => setText(e.target.value)}
                placeholder="e.g. metformin, folic acid, ferrous"
              />
            </span>
          </label>
          <label className="grid gap-1">
            <span className="text-xs font-semibold text-ink-600">Your city or town (optional)</span>
            <input
              className={inputCls}
              value={city}
              maxLength={60}
              onChange={(e) => setCity(e.target.value)}
              placeholder="e.g. Dehradun, Meerut"
            />
          </label>
        </div>

        {/* Safety information kept visible directly beside the search action */}
        <div className="mt-3 flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs leading-relaxed text-amber-900">
          <AlertCircle className="mt-0.5 size-4 shrink-0 text-amber-700" aria-hidden />
          <p>
            {d?.advice ??
              "SakhiSahay never suggests or prescribes medicines. Only check a medicine your doctor has already prescribed, and confirm the dose and salt name with a pharmacist."}
          </p>
        </div>

        {/* Search results */}
        {d && q && (
          <div className="mt-5" aria-live="polite">
            {!d.list_available ? (
              <p className="text-sm text-ink-500">The medicine list is not installed on this server.</p>
            ) : d.matches.length ? (
              <>
                <p className="text-xs font-semibold text-ink-500">
                  On the Jan Aushadhi list ({d.matches.length} shown of {d.total_on_list.toLocaleString()} generics)
                </p>
                <ul className="mt-2 divide-y divide-plum-100 rounded-xl border border-plum-100 bg-ivory-50/50 px-3 text-sm">
                  {d.matches.map((m) => (
                    <li key={m.drug_code} className="flex items-start justify-between gap-3 py-2.5">
                      <span className="font-medium text-ink-900">{m.name}</span>
                      <Badge tone="sage">{m.unit_size}</Badge>
                    </li>
                  ))}
                </ul>
                <p className="mt-2 text-xs text-ink-500">{d.price_note}</p>
              </>
            ) : (
              <p className="text-sm text-ink-700">
                Not found under “{q}”. Try the generic (salt) name printed in smaller text on the strip rather than the brand name.
              </p>
            )}
          </div>
        )}

        {/* Quick actions upfront */}
        {d && (
          <div className="mt-5 flex flex-wrap gap-2.5">
            <a
              href={d.kendra.maps_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex h-10 items-center gap-2 rounded-xl bg-plum-700 px-4 text-sm font-semibold text-white hover:bg-plum-800"
            >
              <MapPin className="size-4" aria-hidden /> Find Jan Aushadhi Kendra{city.trim() ? ` in ${city.trim()}` : " near me"}
            </a>
            <a
              href={d.kendra.official_site}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex h-10 items-center gap-2 rounded-xl border border-plum-200 bg-white px-4 text-sm font-medium text-plum-800 hover:bg-plum-50"
            >
              <ExternalLink className="size-4" aria-hidden /> Official store locator
            </a>
            <a
              href={`tel:${d.kendra.helpline.replace(/-/g, "")}`}
              className="inline-flex h-10 items-center gap-2 rounded-xl border border-ivory-300 bg-white px-4 text-sm font-medium text-ink-700 hover:bg-ivory-100"
            >
              <PhoneCall className="size-4 text-plum-700" aria-hidden /> Helpline {d.kendra.helpline}
            </a>
          </div>
        )}

        {/* Compare online pharmacies when a medicine query is active */}
        {d && q && d.online_pharmacies.length > 0 && (
          <div className="mt-5 border-t border-ivory-200 pt-4">
            <p className="text-xs font-semibold text-ink-600">Compare on online pharmacies</p>
            <div className="mt-2 flex flex-wrap gap-2">
              {d.online_pharmacies.map((p) => (
                <a
                  key={p.name}
                  href={p.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 rounded-full border border-plum-200 bg-white px-3.5 py-1.5 text-sm font-medium text-plum-800 hover:bg-plum-50"
                >
                  {p.name} <ExternalLink className="size-3.5" aria-hidden />
                </a>
              ))}
            </div>
            <p className="mt-2 text-xs text-ink-400">{d.pharmacy_note}</p>
          </div>
        )}
      </Card>

      {/* Collapsed-by-default detailed sections */}
      <div className="space-y-3">
        <details className="group rounded-2xl border border-ivory-300 bg-white">
          <summary className="flex cursor-pointer list-none items-center justify-between px-5 py-4 text-sm font-semibold text-ink-900">
            <span className="flex items-center gap-2">
              <Pill className="size-4 text-plum-700" aria-hidden /> Affordable pads and where to find them
            </span>
            <ChevronDown className="size-4 text-ink-400 transition-transform group-open:rotate-180" aria-hidden />
          </summary>
          <div className="space-y-2 border-t border-ivory-200 px-5 py-4 text-sm text-ink-700">
            <p>
              <strong>Jan Aushadhi Suvidha sanitary pads</strong> are oxo-biodegradable pads sold at <strong>Re 1 per pad</strong> (Rs 4 for a pack of 4) at Pradhan Mantri Bhartiya Janaushadhi Kendras across India.
            </p>
            {d && (
              <ul className="list-disc space-y-1 pl-5 text-sm text-ink-600">
                {d.kendra.how.map((step) => (
                  <li key={step}>{step}</li>
                ))}
                <li>
                  Free helpline:{" "}
                  <a href={`tel:${d.kendra.helpline.replace(/-/g, "")}`} className="font-medium text-plum-700 underline">
                    {d.kendra.helpline}
                  </a>{" "}
                  or search on the <strong>{d.kendra.app}</strong> app.
                </li>
              </ul>
            )}
          </div>
        </details>

        <details className="group rounded-2xl border border-ivory-300 bg-white">
          <summary className="flex cursor-pointer list-none items-center justify-between px-5 py-4 text-sm font-semibold text-ink-900">
            <span>About Jan Aushadhi</span>
            <ChevronDown className="size-4 text-ink-400 transition-transform group-open:rotate-180" aria-hidden />
          </summary>
          <div className="space-y-2 border-t border-ivory-200 px-5 py-4 text-sm text-ink-700">
            {d ? (
              <ul className="list-disc space-y-1.5 pl-5">
                {d.facts.map((f) => (
                  <li key={f.text}>
                    {f.text}{" "}
                    <a href={f.url} target="_blank" rel="noopener noreferrer" className="font-medium text-plum-700 underline">
                      {f.source}
                    </a>
                  </li>
                ))}
                <li>
                  Source list:{" "}
                  <a href={d.list_source.url} target="_blank" rel="noopener noreferrer" className="font-medium text-plum-700 underline">
                    {d.list_source.title}
                  </a>{" "}
                  (as of {d.list_source.as_of}).
                </li>
              </ul>
            ) : (
              <p>
                Pradhan Mantri Bhartiya Janaushadhi Pariyojana (PMBJP) provides quality-tested generic medicines at 50–90% lower prices than branded equivalents.
              </p>
            )}
          </div>
        </details>
      </div>
    </div>
  );
}
