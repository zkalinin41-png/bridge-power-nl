export type Figure = {
  field: string;
  value: string | null;
  dataset: string;
  operator: string;
  snapshot_at: string;
  licence: string;
  licence_url: string | null;
  record_id: string;
  record_url: string;
  map_url: string;
};

export type Area = {
  pc4: string;
  operator: string;
  status: string | null;
  status_label_nl: string | null;
  area_name: string | null;
  municipality: string | null;
  province: string | null;
  lat: number | null;
  lon: number | null;
  status_counts: Record<string, number>;
  queue_mw: number | null;
  queue_requests: number | null;
  capacity_mw: number | null;
  relief_year: number | null;
  record_url: string | null;
  map_url: string | null;
};

export type Congestion = {
  primary: Area;
  others: Area[];
  snapshot_date: string;
  retrieved_at: string;
  mixed_colours: boolean;
  relief_note: string;
  queue_note: string;
  figures: Figure[];
  data_mode: string;
};

export type ComponentRow = { name: string; kw: number | null; kwh: number | null; note: string };

export type Option = {
  id: string;
  name: string;
  badge: string;
  summary: string;
  components: ComponentRow[];
  lead_months: number | null;
  lead_open_ended: boolean;
  lead_basis: string;
  lead_note: string;
};

export type TraceStep = {
  index: number;
  kind: string;
  summary: string;
  tool: string | null;
  inputs: Record<string, unknown>;
  outputs: Record<string, unknown>;
  sources: { title: string; url: string; licence: string }[];
  assumptions: string[];
};

export type ConfigureResult = {
  run_id: string;
  demo: boolean;
  model: string;
  badge: string;
  boundary: { side: string; can: string[]; cannot: string[]; refused: string[]; refusal: string | null };
  location: { label: string; pc4: string; municipality: string | null; resolver: string } | null;
  congestion: Congestion | null;
  load: { peak_kw: number; annual_kwh: number | null; equivalent_full_load_hours: number | null; source: string } | null;
  options: Option[];
  timeline: { id: string; label: string; months: number | null; open_ended: boolean; basis: string }[];
  assumptions: Assumption[];
  headline: string;
  explanation: string;
  spec_markdown: string;
  warnings: string[];
  trace: TraceStep[];
  attribution: string;
};

export type Assumption = {
  id: string;
  label: string;
  value: number;
  unit: string;
  minimum: number;
  maximum: number;
  basis: string;
  detail: string;
};

export type Meta = {
  can: string[];
  cannot: string[];
  attribution: string;
  assumptions: Assumption[];
};

export type GridPoint = {
  pc4: string;
  operator: string;
  status: string | null;
  municipality: string | null;
  lat: number | null;
  lon: number | null;
  record_url: string;
  map_url: string;
};

export type GridIndex = {
  mode: string;
  api_base: string;
  retrieved_at: string;
  content_hash: string;
  checked_on: string;
  note: string;
  history_note: string;
  recent_changes: string[];
  points: GridPoint[];
};

export type SourceStage = {
  id: string;
  name: string;
  status: string;
  refreshed_at: string | null;
  detail: string;
  url: string | null;
};

export type RadarHit = {
  pc4: string;
  operator: string;
  municipality: string | null;
  province: string | null;
  status: string | null;
  area_name: string | null;
  relief_year: number | null;
  queue_mw: number | null;
};

export type Dossier = {
  pc4: string;
  operator: string;
  municipality: string | null;
  badge: string;
  facts: { text: string; url: string }[];
  notices: { id: string; title: string; date: string; abstract: string | null; creator: string; url: string }[];
  applicant: null;
  applicant_note: string;
  notice_note: string;
};
