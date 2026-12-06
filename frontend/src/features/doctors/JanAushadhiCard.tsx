import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ExternalLink, MapPin, Pill, Search } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { api } from "@/lib/api";

const inputCls = "h-10 w-full rounded-xl border border-plum-200 bg-white px-3 text-sm";

/** Jan Aushadhi: check a prescribed medicine against the government generic list and find a Kendra. */
export function JanAushadhiCard({ city }: { city: string }) {
  const [text, setText] = useState("");
  const [q, setQ] = useState("");
  useEffect(() => {
    const t = setTimeout(() => setQ(text.trim()), 300);
    return () => clearTimeout(t);
  }, [text]);
  const res = useQuery({
    queryKey: ["jan-aushadhi", q, city.trim()],
    queryFn: () => api.janAushadhi(q, city.trim()),
  });
  const d = res.data;

  return (
    <Card>
      <h2 className="flex items-center gap-2 font-sans text-base font-semibold text-ink-900">
        <Pill className="size-5 text-plum-700" aria-hidden /> Cheaper medicines: Jan Aushadhi
      </h2>
      <p className="mt-1 text-sm text-ink-500">
        Government generic medicines and Re 1 sanitary pads. Check a medicine your doctor prescribed.
      </p>
      <label className="relative mt-3 block">
        <span className="sr-only">Generic name of a prescribed medicine</span>
        <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-ink-400" aria-hidden />
        <input
          className={`${inputCls} pl-9`}
          value={text}
          maxLength={80}
          onChange={(e) => setText(e.target.value)}
          placeholder="Generic name on the strip, e.g. metformin"
        />
      </label>

      {d && q && (
        <div className="mt-3" aria-live="polite">
          {!d.list_available ? (
            <p className="text-sm text-ink-500">The medicine list is not installed on this server.</p>
          ) : d.matches.length ? (
            <>
              <p className="text-xs text-ink-500">On the Jan Aushadhi list ({d.matches.length} shown):</p>
              <ul className="mt-1 divide-y divide-plum-100 text-sm">
                {d.matches.map((m) => (
                  <li key={m.drug_code} className="flex items-start justify-between gap-3 py-1.5">
                    <span className="text-ink-900">{m.name}</span>
                    <Badge tone="sage">{m.unit_size}</Badge>
                  </li>
                ))}
              </ul>
              <p className="mt-1 text-xs text-ink-400">{d.price_note}</p>
            </>
          ) : (
            <p className="text-sm text-ink-700">
              Not found under this name. Try the generic (salt) name printed on the strip rather than the brand.
            </p>
          )}
        </div>
      )}

      {d && q && d.online_pharmacies.length > 0 && (
        <div className="mt-4">
          <p className="text-xs font-medium text-ink-700">Compare online pharmacies</p>
          <div className="mt-1.5 flex flex-wrap gap-2">
            {d.online_pharmacies.map((p) => (
              <a
                key={p.name}
                href={p.url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 rounded-full border border-plum-200 px-3 py-1 text-sm font-medium text-plum-800 hover:bg-plum-50"
              >
                {p.name} <ExternalLink className="size-3.5" aria-hidden />
              </a>
            ))}
          </div>
          <p className="mt-1.5 text-xs text-ink-400">{d.pharmacy_note}</p>
        </div>
      )}

      {d && <p className="mt-3 rounded-xl bg-amber-100 px-3 py-2 text-xs text-amber-800">{d.advice}</p>}

      {d && (
        <div className="mt-4 grid gap-2 text-sm">
          <a href={d.kendra.maps_url} target="_blank" rel="noopener noreferrer" className="flex items-center gap-2 font-medium text-plum-800 hover:underline">
            <MapPin className="size-4" aria-hidden /> Jan Aushadhi Kendras {city.trim() ? `near ${city.trim()}` : "near me"}
          </a>
          <a href={d.kendra.official_site} target="_blank" rel="noopener noreferrer" className="flex items-center gap-2 font-medium text-plum-800 hover:underline">
            <ExternalLink className="size-4" aria-hidden /> Official store locator (janaushadhi.gov.in)
          </a>
          <p className="text-xs text-ink-500">
            Free helpline <a href={`tel:${d.kendra.helpline.replace(/-/g, "")}`} className="font-medium text-plum-800">{d.kendra.helpline}</a>, or the {d.kendra.app} app.
          </p>
        </div>
      )}

      {d && (
        <ul className="mt-4 space-y-1 border-t border-plum-100 pt-3 text-xs text-ink-500">
          {d.facts.map((f) => (
            <li key={f.text}>
              {f.text}{" "}
              <a href={f.url} target="_blank" rel="noopener noreferrer" className="underline">{f.source}</a>
            </li>
          ))}
          <li>
            List: <a href={d.list_source.url} target="_blank" rel="noopener noreferrer" className="underline">{d.list_source.title}</a>
          </li>
        </ul>
      )}
    </Card>
  );
}
