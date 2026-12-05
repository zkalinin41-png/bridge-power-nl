import { useEffect, useMemo, useRef, useState } from "react";
import { cancelRun, getAreas, getMeta, getSources, streamRun, type StepEvent } from "./api";
import type { Area, Assumption, ConfigureResult, SourceStage } from "./types";

type Run = { id: string; title: string; at: number; result: ConfigureResult };
type Tab = "comparison" | "map" | "spec" | "sources";

const TIPS: Record<string, string> = {
  "BESS + genset": "Battery energy storage plus a generator. The battery covers a short peak. The generator covers the rest of the unserved peak.",
  "CHP / WKK hybrid": "Combined heat and power (WKK). Electric output covers part of the peak, with a short battery on the remainder.",
  Blokstroom: "A time-bounded grid contract. This is not extra hardware, and no lead time is published here.",
  Capaciteitsbeperkingscontract: "A contract to limit capacity when the operator asks. It does not add firm kilowatts.",
};

const STATUS: Record<string, string> = {
  red: "Red",
  orange: "Orange",
  yellow: "Yellow",
  transparent: "Open",
  no_information: "Unknown",
};

function statusWord(code: string | null) {
  return STATUS[code ?? ""] ?? "Unknown";
}

function chip(step: StepEvent) {
  if (step.kind === "guardrail" || step.kind === "draft") return "Thought";
  if (step.tool === "size_options") return "Edited";
  return "Read";
}

function formatWhen(value: string | null) {
  if (!value) return "Not a remote refresh";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

function dayLabel(at: number) {
  const date = new Date(at);
  const today = new Date();
  if (date.toDateString() === today.toDateString()) return "Today";
  return date.toLocaleDateString("en-GB", { day: "numeric", month: "short" });
}

export function App() {
  const [areas, setAreas] = useState<Area[]>([]);
  const [assumptions, setAssumptions] = useState<Assumption[]>([]);
  const [defaults, setDefaults] = useState<Record<string, number>>({});
  const [overrides, setOverrides] = useState<Record<string, number>>({});
  const [sources, setSources] = useState<SourceStage[]>([]);
  const [attribution, setAttribution] = useState("");
  const [query, setQuery] = useState("");
  const [peak, setPeak] = useState("");
  const [annual, setAnnual] = useState("");
  const [csvName, setCsvName] = useState("");
  const [csvText, setCsvText] = useState("");
  const [steps, setSteps] = useState<StepEvent[]>([]);
  const [result, setResult] = useState<ConfigureResult | null>(null);
  const [running, setRunning] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [cancelled, setCancelled] = useState(false);
  const [tab, setTab] = useState<Tab>("comparison");
  const [selected, setSelected] = useState<string | null>(null);
  const [settings, setSettings] = useState(false);
  const [runs, setRuns] = useState<Run[]>([]);
  const [sidebarQuery, setSidebarQuery] = useState("");
  const abort = useRef<AbortController | null>(null);
  const runId = useRef("");
  const started = useRef(0);
  const runningRef = useRef(false);

  useEffect(() => {
    void getMeta().then((meta) => {
      setAssumptions(meta.assumptions);
      setAttribution(meta.attribution);
      const base: Record<string, number> = {};
      for (const item of meta.assumptions) base[item.id] = item.value;
      setDefaults(base);
    });
    void getSources().then((flow) => setSources(flow.stages));
    void refreshAreas();
  }, []);

  useEffect(() => {
    if (!running) return;
    const timer = window.setInterval(() => setElapsed((Date.now() - started.current) / 1000), 200);
    return () => window.clearInterval(timer);
  }, [running]);

  async function refreshAreas(q = "") {
    setAreas(await getAreas(q));
  }

  function remember(next: ConfigureResult) {
    const title = `${next.location?.pc4 ?? "Run"} · ${next.load?.peak_kw ?? ""} kW`;
    setRuns((current) => [{ id: next.run_id, title, at: Date.now(), result: next }, ...current].slice(0, 20));
    setResult(next);
    setSelected(next.congestion?.primary.pc4 ?? null);
    void refreshAreas();
  }

  async function send(sample?: { query: string; peak: string }) {
    const location = sample?.query ?? query;
    const peakKw = sample?.peak ?? peak;
    if (!location.trim() || !peakKw || runningRef.current) return;
    runningRef.current = true;
    abort.current?.abort();
    const controller = new AbortController();
    abort.current = controller;
    setRunning(true);
    setCancelled(false);
    setError(null);
    setResult(null);
    setSteps([]);
    started.current = Date.now();
    setElapsed(0);
    const body: Record<string, unknown> = {
      query: location,
      peak_kw: Number(peakKw),
      assumptions: overrides,
      note: "",
    };
    if (!sample && annual) body.annual_kwh = Number(annual);
    if (!sample && csvText) body.csv_text = csvText;
    await streamRun(
      body,
      {
        onStart: (id) => {
          runId.current = id;
        },
        onStep: (step) => setSteps((current) => [...current, step]),
        onResult: (next) => {
          if (controller.signal.aborted) return;
          runningRef.current = false;
          setRunning(false);
          remember(next);
        },
        onCancel: () => {
          runningRef.current = false;
          setRunning(false);
          setCancelled(true);
        },
        onError: (message) => {
          runningRef.current = false;
          setRunning(false);
          setError(message);
        },
      },
      controller.signal,
    ).catch((err: unknown) => {
      if (err instanceof DOMException && err.name === "AbortError") return;
      runningRef.current = false;
      setRunning(false);
      setError(err instanceof Error ? err.message : "The run failed.");
    });
  }

  function stop() {
    runningRef.current = false;
    abort.current?.abort();
    if (runId.current) void cancelRun(runId.current);
    setRunning(false);
    setCancelled(true);
  }

  const shown = useMemo(() => {
    const needle = sidebarQuery.trim().toLowerCase();
    if (!needle) return areas;
    return areas.filter(
      (area) =>
        area.pc4.includes(needle) ||
        area.operator.toLowerCase().includes(needle) ||
        (area.municipality ?? "").toLowerCase().includes(needle),
    );
  }, [areas, sidebarQuery]);
  const leads = shown.filter((area) => area.status === "red");
  const focus = areas.find((area) => area.pc4 === (result?.congestion?.primary.pc4 ?? selected)) ?? shown[0];
  const matter = assumptions.filter((item) => relevant(item.id, result?.congestion?.primary.status ?? null));

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          Bridge Power
          <button
            data-testid="theme-toggle"
            className="chip"
            style={{ marginLeft: "auto" }}
            onClick={() => {
              const next = !document.documentElement.classList.contains("light");
              document.documentElement.classList.toggle("light", next);
              localStorage.setItem("bridge-theme", next ? "light" : "dark");
            }}
          >
            Theme
          </button>
        </div>
        <div className="section-label">Runs</div>
        <div className="scroll" style={{ maxHeight: 160 }} data-testid="runs">
          {groupRuns(runs).map(([label, items]) => (
            <div key={label}>
              <div className="section-label">{label}</div>
              {items.map((run: Run) => (
                <button key={run.id} className="row" onClick={() => setResult(run.result)}>
                  <span>{run.title}</span>
                </button>
              ))}
            </div>
          ))}
          {!runs.length ? <div className="section-label">No runs yet</div> : null}
        </div>
        <div className="section-label">Areas</div>
        <input
          aria-label="Filter areas"
          placeholder="Filter areas"
          value={sidebarQuery}
          onChange={(event) => {
            setSidebarQuery(event.target.value);
            if (event.target.value.trim().length === 4) void refreshAreas(event.target.value.trim());
          }}
          style={{ margin: "0 12px 6px", background: "var(--raised)", border: "1px solid var(--line)", borderRadius: 8, padding: "5px 8px" }}
        />
        <div className="scroll" data-testid="areas">
          {shown.map((area) => (
            <button
              key={`${area.pc4}-${area.operator}`}
              className={focus?.pc4 === area.pc4 && focus.operator === area.operator ? "row active" : "row"}
              onClick={() => setSelected(area.pc4)}
            >
              <i className={`dot ${area.status ?? "unknown"}`} />
              <span>
                {area.pc4} {area.municipality}
                <div className="meta">{area.operator} · {statusWord(area.status)}</div>
              </span>
            </button>
          ))}
        </div>
        <div className="section-label">Leads</div>
        <div className="scroll" data-testid="leads" style={{ maxHeight: 180 }}>
          {leads.map((area) => (
            <button key={`lead-${area.pc4}-${area.operator}`} className="row" onClick={() => setSelected(area.pc4)}>
              <i className="dot red" />
              <span>
                {area.pc4}
                <div className="meta">{area.municipality} · {area.operator}</div>
              </span>
            </button>
          ))}
          {!leads.length ? <div className="section-label">No red areas in this list</div> : null}
        </div>
      </aside>
      <section className="center">
        <div className="thread">
          {!result && !running && !steps.length ? (
            <div className="empty" data-testid="empty">
              <h1>Compare a bridge with waiting for the grid.</h1>
              <p>Enter a postcode and a peak. The comparison is indicative, not a connection offer.</p>
              <div className="prompts">
                <button className="prompt" data-testid="sample-1015" onClick={() => void send({ query: "1015", peak: "400" })}>
                  1015, 400 kW peak
                </button>
                <button className="prompt" onClick={() => void send({ query: "3511", peak: "800" })}>
                  3511, 800 kW peak
                </button>
              </div>
            </div>
          ) : null}
          <div data-testid="steps">
            {steps.map((step) => (
              <div className="step" key={step.index}>
                <span className="tag">{chip(step)}</span>
                <span>{step.summary}</span>
              </div>
            ))}
          </div>
          {running ? (
            <div className="step">
              <span className="elapsed" data-testid="elapsed">{elapsed.toFixed(1)}s</span>
            </div>
          ) : null}
          {cancelled ? <p data-testid="cancelled">Cancelled.</p> : null}
          {error ? <p role="alert">{error}</p> : null}
          {result ? <ResultCard result={result} /> : null}
        </div>
        <div className="composer-wrap">
          <form
            className="composer"
            data-testid="composer"
            onSubmit={(event) => {
              event.preventDefault();
              void send();
            }}
          >
            <span className="chip">Indicative</span>
            <div className="fields">
              <input className="pc" aria-label="Location" placeholder="Postcode or address" value={query} onChange={(event) => setQuery(event.target.value)} />
              <input className="num" aria-label="Peak kW" placeholder="Peak kW" inputMode="decimal" value={peak} onChange={(event) => setPeak(event.target.value)} />
              <input className="num" aria-label="Annual kWh" placeholder="Annual kWh" inputMode="decimal" value={annual} onChange={(event) => setAnnual(event.target.value)} />
              {csvName ? <span className="chip">{csvName}</span> : null}
            </div>
            <label className="chip" style={{ cursor: "pointer" }}>
              Attach
              <input
                className="file"
                aria-label="Hourly CSV"
                type="file"
                accept=".csv,text/csv"
                onChange={async (event) => {
                  const file = event.target.files?.[0];
                  setCsvName(file?.name ?? "");
                  setCsvText(file ? await file.text() : "");
                }}
              />
            </label>
            {running ? (
              <button
                type="button"
                className="stop"
                data-testid="cancel"
                aria-label="Cancel"
                onClick={(event) => {
                  event.preventDefault();
                  event.stopPropagation();
                  stop();
                }}
              >
                <Square />
              </button>
            ) : (
              <button type="submit" className="send" data-testid="send" aria-label="Send">
                <Arrow />
              </button>
            )}
          </form>
        </div>
      </section>
      <aside className="pane">
        <div className="tabs">
          {(["comparison", "map", "spec", "sources"] as Tab[]).map((item) => (
            <button key={item} className={tab === item ? "on" : ""} onClick={() => setTab(item)}>
              {item === "comparison" ? "Comparison" : item === "map" ? "Map" : item === "spec" ? "Spec" : "Sources"}
            </button>
          ))}
          <button style={{ marginLeft: "auto" }} onClick={() => setSettings(true)} aria-label="Assumptions">
            Settings
          </button>
        </div>
        <div className="body">
          {tab === "comparison" ? <Chart result={result} /> : null}
          {tab === "map" ? <AreaMap areas={shown} focus={focus} /> : null}
          {tab === "spec" && result ? (
            <div>
              <div style={{ display: "flex", gap: 8, marginBottom: 8 }}>
                <a href={`/api/runs/${result.run_id}/spec.md`}>Markdown</a>
                <a href={`/api/runs/${result.run_id}/spec.pdf`}>PDF</a>
              </div>
              <div className="doc" data-testid="spec">{result.spec_markdown}</div>
            </div>
          ) : null}
          {tab === "spec" && !result ? <p className="meta">Run a comparison to draft the sheet.</p> : null}
          {tab === "sources" ? <Sources stages={sources} attribution={attribution} /> : null}
        </div>
      </aside>
      {settings ? (
        <div className="dialog-back" onClick={() => setSettings(false)}>
          <div className="dialog" onClick={(event) => event.stopPropagation()} data-testid="assumptions">
            <h2>Assumptions</h2>
            {matter.map((item) => {
              const value = overrides[item.id] ?? item.value;
              const changed = value !== defaults[item.id];
              return (
                <label key={item.id}>
                  {item.label}
                  {changed ? <span className="changed"> Changed</span> : null}
                  <input
                    aria-label={item.label}
                    value={String(value)}
                    onChange={(event) =>
                      setOverrides((current) => ({ ...current, [item.id]: Number(event.target.value) }))
                    }
                  />
                  <span>{item.basis === "cited" ? "Cited" : "Project assumption"} · {item.unit}</span>
                </label>
              );
            })}
            <button
              className="prompt"
              onClick={() => {
                setOverrides({});
              }}
            >
              Reset
            </button>
          </div>
        </div>
      ) : null}
    </div>
  );
}

function relevant(id: string, status: string | null) {
  const fraction = {
    red: "unserved_fraction_red",
    orange: "unserved_fraction_orange",
    yellow: "unserved_fraction_yellow",
    transparent: "unserved_fraction_transparent",
  }[status ?? "red"];
  const keep = new Set([
    fraction ?? "unserved_fraction_red",
    "bess_share_of_unserved",
    "bess_duration_h",
    "bess_depth_of_discharge",
    "bess_lead_months",
    "genset_share_of_unserved",
    "genset_lead_months",
    "wkk_electric_share_of_unserved",
    "wkk_heat_to_power",
    "wkk_bess_duration_h",
    "wkk_lead_months_min",
  ]);
  return keep.has(id);
}

function ResultCard({ result }: { result: ConfigureResult }) {
  const area = result.congestion?.primary;
  return (
    <div data-testid="result">
      <div style={{ display: "flex", gap: 6, marginTop: 12 }}>
        <span className="badge">Indicative</span>
        <span className="badge">{result.boundary.side === "can" ? "Can" : "Refused"}</span>
      </div>
      <p className="headline" data-testid="headline">{result.headline}</p>
      {result.boundary.refusal ? <p>{result.boundary.refusal}</p> : null}
      <div className="metrics">
        <div className="metric"><span>Status</span><b>{statusWord(area?.status ?? null)}</b></div>
        <div className="metric"><span>Queue</span><b>{area?.queue_mw == null ? "Not published" : `${trim(area.queue_mw)} MW`}</b></div>
        <div className="metric"><span>Capacity</span><b>{area?.capacity_mw == null ? "Not published" : `${trim(area.capacity_mw)} MW`}</b></div>
        <div className="metric"><span>Relief year</span><b>{area?.relief_year ?? "Not published"}</b></div>
      </div>
      <table className="table">
        <thead>
          <tr><th>Option</th><th>Size</th><th>Lead</th></tr>
        </thead>
        <tbody>
          {result.options.map((option) => (
            <tr key={option.id} title={TIPS[option.name] ?? option.lead_note}>
              <td>{option.name}</td>
              <td>
                {option.components.map((item) => (
                  <div key={item.name}>{item.name}: {item.kw ?? "—"} kW{item.kwh != null ? ` · ${item.kwh} kWh` : ""}</div>
                ))}
              </td>
              <td>{leadLabel(option.lead_months, option.lead_open_ended)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Chart({ result }: { result: ConfigureResult | null }) {
  const rows = result?.timeline ?? [];
  const finite = rows.filter((row) => row.months != null && !row.open_ended).map((row) => row.months ?? 0);
  const scale = Math.max(12, ...finite, 1);
  return (
    <div data-testid="chart">
      {!rows.length ? <p className="meta">The comparison chart appears after a run.</p> : null}
      {rows.map((row) => (
        <div className="bar-row" key={row.id}>
          <span>{row.label}</span>
          <div className={`track ${row.months == null ? "unknown" : ""} ${row.open_ended ? "open" : ""}`}>
            {row.months != null ? <i style={{ width: `${Math.min(100, (row.months / scale) * 100)}%` }} /> : null}
          </div>
          <span>{leadLabel(row.months, row.open_ended)}</span>
        </div>
      ))}
    </div>
  );
}

function AreaMap({ areas, focus }: { areas: Area[]; focus: Area | undefined }) {
  const dots = areas.filter((area) => area.lat != null && area.lon != null);
  return (
    <svg className="map" viewBox="0 0 360 420" data-testid="map" role="img" aria-label="Areas">
      {dots.map((area) => {
        const x = (((area.lon ?? 0) - 3.2) / 4.2) * 340 + 10;
        const y = ((53.6 - (area.lat ?? 0)) / 3.1) * 400 + 10;
        const on = focus?.pc4 === area.pc4;
        return <circle key={`${area.pc4}-${area.operator}`} cx={x} cy={y} r={on ? 6 : 3.5} fill={on ? "var(--accent)" : "var(--muted)"} />;
      })}
    </svg>
  );
}

function Sources({ stages, attribution }: { stages: SourceStage[]; attribution: string }) {
  return (
    <div data-testid="sources-panel">
      {stages.map((stage, index) => (
        <div className="source" key={stage.id}>
          <div>{index + 1}. {stage.name} <span className="badge">{stage.status}</span></div>
          <div className="meta">{stage.detail}</div>
          <div className="meta">Refreshed {formatWhen(stage.refreshed_at)}</div>
          {stage.url ? <a href={stage.url}>{stage.url}</a> : null}
        </div>
      ))}
      <p className="meta" style={{ whiteSpace: "normal" }}>{attribution}</p>
    </div>
  );
}

function leadLabel(months: number | null, open: boolean) {
  if (months == null) return "Unknown";
  return open ? `> ${months} mo` : `${months} mo`;
}

function trim(value: number) {
  return value.toFixed(2).replace(/\.?0+$/, "");
}

function groupRuns(runs: Run[]) {
  const groups = new Map<string, Run[]>();
  for (const run of runs) {
    const label = dayLabel(run.at);
    groups.set(label, [...(groups.get(label) ?? []), run]);
  }
  return [...groups.entries()];
}

function Arrow() {
  return (
    <svg width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="currentColor" strokeWidth="1.5">
      <path d="M7 11V3M7 3L3.5 6.5M7 3l3.5 3.5" />
    </svg>
  );
}

function Square() {
  return (
    <svg width="12" height="12" viewBox="0 0 12 12">
      <rect x="2.5" y="2.5" width="7" height="7" rx="1" fill="currentColor" />
    </svg>
  );
}
