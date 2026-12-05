import { useEffect, useState } from "react";
import { getDossier, getRadar } from "../api";
import type { Dossier, RadarHit } from "../types";
import { Badge, TextInput } from "../ui";

export function Radar() {
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<RadarHit[]>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [dossier, setDossier] = useState<Dossier | null>(null);

  useEffect(() => {
    let cancel = false;
    getRadar(query)
      .then((page) => {
        if (!cancel) {
          setHits(page.hits);
          setTotal(page.total);
          setError(null);
        }
      })
      .catch((err: unknown) => {
        if (!cancel) setError(err instanceof Error ? err.message : "Failed");
      });
    return () => {
      cancel = true;
    };
  }, [query]);

  return (
    <div className="grid gap-3">
      <div className="flex items-center gap-2">
        <TextInput aria-label="Search red areas" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Postcode or municipality" />
        <span className="text-muted-foreground">{total} red rows in this view</span>
      </div>
      {error ? <p role="alert">{error}</p> : null}
      {!hits.length && !error ? <p className="text-muted-foreground">No red area matches.</p> : null}
      <div className="overflow-x-auto rounded-md border border-border">
        <table className="w-full border-collapse text-left">
          <thead className="bg-muted text-[12px] text-muted-foreground">
            <tr>
              <th className="px-2 py-1.5 font-medium">Postcode</th>
              <th className="px-2 py-1.5 font-medium">Operator</th>
              <th className="px-2 py-1.5 font-medium">Municipality</th>
              <th className="px-2 py-1.5 font-medium">Year</th>
            </tr>
          </thead>
          <tbody>
            {hits.map((hit) => (
              <tr
                key={`${hit.pc4}-${hit.operator}`}
                className="cursor-pointer border-t border-border hover:bg-muted"
                onClick={() => {
                  void getDossier(hit.pc4, hit.operator).then(setDossier).catch((err: unknown) => {
                    setError(err instanceof Error ? err.message : "Failed");
                  });
                }}
              >
                <td className="px-2 py-1.5">{hit.pc4}</td>
                <td className="px-2 py-1.5">{hit.operator}</td>
                <td className="px-2 py-1.5">{hit.municipality}</td>
                <td className="num px-2 py-1.5">{hit.relief_year ?? "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {dossier ? (
        <aside className="rounded-md border border-border bg-card p-3" data-testid="dossier">
          <div className="mb-2 flex items-center gap-2">
            <h2 className="font-medium">
              {dossier.pc4} {dossier.operator}
            </h2>
            <Badge>{dossier.badge}</Badge>
          </div>
          <p className="mb-2 text-muted-foreground">{dossier.applicant_note}</p>
          <p className="mb-2 text-muted-foreground">{dossier.notice_note}</p>
          <ul className="grid gap-2">
            {dossier.facts.map((fact) => (
              <li key={fact.url + fact.text}>
                <a className="underline" href={fact.url}>
                  {fact.text}
                </a>
              </li>
            ))}
          </ul>
        </aside>
      ) : null}
    </div>
  );
}
