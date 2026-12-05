import { useEffect, useState } from "react";
import { getSources } from "../api";
import type { SourceStage } from "../types";
import { Badge } from "../ui";

export function Sources() {
  const [stages, setStages] = useState<SourceStage[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getSources()
      .then((flow) => setStages(flow.stages))
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "Failed"));
  }, []);

  if (error) return <p role="alert">{error}</p>;
  if (!stages.length) return <p className="text-muted-foreground">Loading sources.</p>;

  return (
    <ol className="grid gap-2" data-testid="sources-panel">
      {stages.map((stage, index) => (
        <li key={stage.id} className="rounded-md border border-border bg-card p-3">
          <div className="flex items-center gap-2">
            <span className="num text-muted-foreground">{index + 1}</span>
            <h2 className="font-medium">{stage.name}</h2>
            <Badge tone="neutral">{stage.status}</Badge>
          </div>
          <p className="mt-1 text-muted-foreground">{stage.detail}</p>
          <p className="num mt-1 text-[12px] text-muted-foreground">
            Refreshed {stage.refreshed_at ?? "not a remote refresh"}
          </p>
          {stage.url ? (
            <a className="underline" href={stage.url}>
              {stage.url}
            </a>
          ) : null}
        </li>
      ))}
    </ol>
  );
}
