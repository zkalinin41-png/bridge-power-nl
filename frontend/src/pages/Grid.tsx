import { useEffect, useState } from "react";
import { getGrid } from "../api";
import type { GridIndex, GridPoint } from "../types";

const colours: Record<string, string> = {
  red: "#b42318",
  orange: "#b54708",
  yellow: "#a15c07",
  transparent: "#0e8a6a",
  no_information: "#98a2b3",
};

export function Grid() {
  const [data, setData] = useState<GridIndex | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<GridPoint | null>(null);

  useEffect(() => {
    getGrid()
      .then(setData)
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "Failed"));
  }, []);

  if (error) return <p role="alert">{error}</p>;
  if (!data) return <p className="text-muted-foreground">Loading the fixture.</p>;

  return (
    <div className="grid gap-3 lg:grid-cols-[1fr_280px]">
      <div>
        <p className="mb-2 text-muted-foreground">
          Snapshot {data.retrieved_at} · {data.mode} · checked {data.checked_on}
        </p>
        <svg viewBox="0 0 400 460" className="w-full rounded-md border border-border bg-card" role="img" aria-label="Postcode dots">
          {data.points.map((point) => {
            if (point.lat == null || point.lon == null) return null;
            const x = ((point.lon - 3.2) / 4.2) * 380 + 10;
            const y = ((53.6 - point.lat) / 3.1) * 440 + 10;
            return (
              <circle
                key={`${point.pc4}-${point.operator}`}
                cx={x}
                cy={y}
                r={6}
                fill={colours[point.status ?? ""] ?? "#667085"}
                onClick={() => setSelected(point)}
              >
                <title>
                  {point.pc4} {point.operator} {point.status}
                </title>
              </circle>
            );
          })}
        </svg>
        <p className="mt-2 text-[12px] text-muted-foreground">{data.note}</p>
      </div>
      <aside className="rounded-md border border-border bg-card p-3" data-testid="area-detail">
        {selected ? (
          <div className="grid gap-2">
            <h2 className="font-medium">
              {selected.pc4} {selected.operator}
            </h2>
            <p>
              {selected.municipality} · {selected.status}
            </p>
            <a className="underline" href={selected.record_url}>
              API record
            </a>
            <a className="underline" href={selected.map_url}>
              Map on netcongestie-nl
            </a>
          </div>
        ) : (
          <p className="text-muted-foreground">Select a dot. The fixture is a handful of postcodes, not the national file.</p>
        )}
        <h3 className="mt-4 font-medium">History</h3>
        <p className="text-muted-foreground">{data.history_note}</p>
        {data.recent_changes.length ? (
          <ul>
            {data.recent_changes.map((change) => (
              <li key={change}>{change}</li>
            ))}
          </ul>
        ) : (
          <p className="text-muted-foreground">No colour changes in this snapshot.</p>
        )}
      </aside>
    </div>
  );
}
