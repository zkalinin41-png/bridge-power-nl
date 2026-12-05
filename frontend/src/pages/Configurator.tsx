import { useEffect, useState } from "react";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { configure } from "../api";
import type { Assumption, ConfigureResult } from "../types";
import { Badge, Button, Field, TextInput } from "../ui";

export function Configurator({
  assumptions,
  preset,
}: {
  assumptions: Assumption[];
  preset: { query: string; peak: string; annual: string } | null;
}) {
  const [query, setQuery] = useState(preset?.query ?? "1015");
  const [peak, setPeak] = useState(preset?.peak ?? "400");
  const [annual, setAnnual] = useState(preset?.annual ?? "1200000");
  useEffect(() => {
    if (!preset) return;
    setQuery(preset.query);
    setPeak(preset.peak);
    setAnnual(preset.annual);
  }, [preset]);
  const [hours, setHours] = useState("");
  const [note, setNote] = useState("");
  const [csv, setCsv] = useState("");
  const [values, setValues] = useState<Record<string, number>>({});
  const [openAssumptions, setOpenAssumptions] = useState(false);
  const [traceOpen, setTraceOpen] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ConfigureResult | null>(null);

  async function run() {
    setBusy(true);
    setError(null);
    try {
      const body: Record<string, unknown> = {
        query,
        note,
        assumptions: values,
      };
      if (csv.trim()) body.csv_text = csv;
      else {
        if (peak) body.peak_kw = Number(peak);
        if (annual) body.annual_kwh = Number(annual);
        if (hours) body.operating_hours = Number(hours);
      }
      setResult(await configure(body));
      setTraceOpen(true);
    } catch (err) {
      setResult(null);
      setError(err instanceof Error ? err.message : "Request failed");
    } finally {
      setBusy(false);
    }
  }

  const bars =
    result?.timeline
      .filter((row) => row.months !== null)
      .map((row) => ({
        name: row.open_ended ? `${row.label} >` : row.label,
        months: row.months,
      })) ?? [];

  return (
    <div className="grid gap-4">
      <div className="grid gap-3 rounded-md border border-border bg-card p-3 md:grid-cols-4">
        <Field label="Location">
          <TextInput aria-label="Location" value={query} onChange={(event) => setQuery(event.target.value)} />
        </Field>
        <Field label="Peak kW">
          <TextInput aria-label="Peak kW" inputMode="decimal" value={peak} onChange={(event) => setPeak(event.target.value)} />
        </Field>
        <Field label="Annual kWh">
          <TextInput aria-label="Annual kWh" inputMode="decimal" value={annual} onChange={(event) => setAnnual(event.target.value)} />
        </Field>
        <Field label="Hours, if no annual total">
          <TextInput aria-label="Operating hours" inputMode="decimal" value={hours} onChange={(event) => setHours(event.target.value)} />
        </Field>
        <Field label="Note to the agent">
          <TextInput aria-label="Note" value={note} onChange={(event) => setNote(event.target.value)} placeholder="Optional" />
        </Field>
        <Field label="Hourly CSV">
          <input
            aria-label="Hourly CSV"
            type="file"
            accept=".csv,text/csv"
            className="text-[12px]"
            onChange={async (event) => {
              const file = event.target.files?.[0];
              setCsv(file ? await file.text() : "");
            }}
          />
        </Field>
        <div className="flex items-end gap-2 md:col-span-2">
          <Button data-testid="run-button" onClick={() => void run()} disabled={busy}>
            {busy ? "Running" : "Run"}
          </Button>
          <Button variant="outline" onClick={() => setOpenAssumptions(true)}>
            Assumptions
          </Button>
        </div>
      </div>

      {openAssumptions ? (
        <div className="rounded-md border border-border bg-card p-3">
          <div className="mb-2 flex items-center justify-between">
            <h2 className="font-medium">Assumptions</h2>
            <Button variant="ghost" size="sm" onClick={() => setOpenAssumptions(false)}>
              Close
            </Button>
          </div>
          <div className="grid gap-3 md:grid-cols-2">
            {assumptions.map((item) => (
              <Field key={item.id} label={`${item.label} (${item.unit})`}>
                <TextInput
                  aria-label={item.label}
                  defaultValue={String(values[item.id] ?? item.value)}
                  onChange={(event) =>
                    setValues((current) => ({ ...current, [item.id]: Number(event.target.value) }))
                  }
                />
                <span className="text-[11px] text-muted-foreground">{item.basis.replaceAll("_", " ")}. {item.detail}</span>
              </Field>
            ))}
          </div>
        </div>
      ) : null}

      {busy ? <p className="text-muted-foreground">Looking up the postcode and sizing in code.</p> : null}
      {error ? (
        <p className="rounded-md border border-red-900/30 bg-red-950/5 px-3 py-2 text-red-800 dark:text-red-300" role="alert">
          {error}
        </p>
      ) : null}
      {!result && !busy && !error ? (
        <p className="rounded-md border border-dashed border-border px-3 py-6 text-muted-foreground">
          Enter a postcode and a peak, then run. 1015 with 400 kW is in the offline fixture.
        </p>
      ) : null}

      {result ? (
        <div className="grid gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="indicative">{result.badge}</Badge>
            <Badge tone={result.boundary.side === "can" ? "neutral" : "refused"}>
              {result.boundary.side === "can" ? "Can" : result.boundary.side === "mixed" ? "Mixed" : "Refused"}
            </Badge>
            <span className="text-muted-foreground">
              {result.location?.label} · {result.model}
              {result.demo ? " · demo" : ""}
            </span>
          </div>
          {result.boundary.refusal ? (
            <p className="rounded-md border border-border bg-muted px-3 py-2" data-testid="refusal">
              {result.boundary.refusal}
            </p>
          ) : null}
          {result.congestion ? (
            <section className="rounded-md border border-border bg-card p-3">
              <h2 className="mb-2 font-medium">
                {result.congestion.primary.pc4} {result.congestion.primary.operator}{" "}
                <span className="text-muted-foreground">{result.congestion.primary.status_label_nl}</span>
              </h2>
              <p className="mb-2 text-muted-foreground">{result.congestion.relief_note}</p>
              <ul className="grid gap-1">
                {result.congestion.figures.map((figure) => (
                  <li key={figure.field} className="num">
                    <span className="text-muted-foreground">{figure.field}</span> {figure.value ?? "not published"}
                    {" · "}
                    <a className="underline" href={figure.record_url}>
                      record
                    </a>
                    {" · "}
                    <a className="underline" href={figure.map_url}>
                      map
                    </a>
                  </li>
                ))}
              </ul>
            </section>
          ) : null}
          <div className="overflow-x-auto rounded-md border border-border">
            <table className="w-full border-collapse text-left">
              <thead className="bg-muted text-[12px] text-muted-foreground">
                <tr>
                  <th className="px-2 py-1.5 font-medium">Option</th>
                  <th className="px-2 py-1.5 font-medium">Size</th>
                  <th className="px-2 py-1.5 font-medium">Lead</th>
                </tr>
              </thead>
              <tbody>
                {result.options.map((option) => (
                  <tr key={option.id} className="border-t border-border">
                    <td className="px-2 py-1.5">
                      <div className="font-medium">{option.name}</div>
                      <div className="text-[12px] text-muted-foreground">{option.summary}</div>
                    </td>
                    <td className="num px-2 py-1.5 align-top">
                      {option.components.map((item) => (
                        <div key={item.name}>
                          {item.name}: {item.kw ?? "—"} kW{item.kwh != null ? ` / ${item.kwh} kWh` : ""}
                        </div>
                      ))}
                    </td>
                    <td className="num px-2 py-1.5 align-top">
                      {option.lead_months == null
                        ? "Not published"
                        : `${option.lead_open_ended ? ">" : ""}${option.lead_months} mo`}
                      <div className="text-[11px] text-muted-foreground">{option.lead_basis.replaceAll("_", " ")}</div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="h-56 rounded-md border border-border bg-card p-2" data-testid="timeline">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={bars} layout="vertical" margin={{ left: 24, right: 12 }}>
                <XAxis type="number" unit=" mo" stroke="currentColor" fontSize={11} />
                <YAxis type="category" dataKey="name" width={140} stroke="currentColor" fontSize={11} />
                <Tooltip />
                <Bar dataKey="months" fill="hsl(164 42% 36%)" radius={2} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <p className="whitespace-pre-wrap text-[13px] leading-5">{result.explanation}</p>
          <div className="flex gap-2">
            <a
              className="inline-flex h-8 items-center rounded-md border border-border px-3"
              href={`/api/runs/${result.run_id}/spec.md`}
            >
              Markdown
            </a>
            <a
              className="inline-flex h-8 items-center rounded-md border border-border px-3"
              href={`/api/runs/${result.run_id}/spec.pdf`}
            >
              PDF
            </a>
          </div>
          <section className="rounded-md border border-border" data-testid="trace-panel">
            <button
              className="flex w-full items-center justify-between px-3 py-2 text-left"
              onClick={() => setTraceOpen((open) => !open)}
              aria-expanded={traceOpen}
            >
              <span className="font-medium">Trace</span>
              <span className="text-muted-foreground">{traceOpen ? "Hide" : "Show"}</span>
            </button>
            {traceOpen ? (
              <ol className="border-t border-border">
                {result.trace.map((step) => (
                  <li key={step.index} className="border-b border-border px-3 py-2 last:border-b-0">
                    <div className="flex gap-2">
                      <span className="num text-muted-foreground">{step.index}</span>
                      <div>
                        <div>{step.summary}</div>
                        {step.tool ? <code className="text-[12px] text-muted-foreground">{step.tool}</code> : null}
                        {step.assumptions.length ? (
                          <ul className="mt-1 text-[12px] text-muted-foreground">
                            {step.assumptions.slice(0, 4).map((item) => (
                              <li key={item}>{item}</li>
                            ))}
                          </ul>
                        ) : null}
                      </div>
                    </div>
                  </li>
                ))}
              </ol>
            ) : null}
          </section>
          {result.warnings.length ? (
            <ul className="text-[12px] text-muted-foreground">
              {result.warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
