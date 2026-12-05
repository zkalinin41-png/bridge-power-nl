import type { ConfigureResult, Dossier, GridIndex, Meta, RadarHit, SourceStage } from "./types";

async function read<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init);
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      /* keep status text */
    }
    throw new Error(detail);
  }
  return response.json() as Promise<T>;
}

export function getMeta() {
  return read<Meta>("/api/meta");
}

export function configure(body: Record<string, unknown>) {
  return read<ConfigureResult>("/api/configure", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function getGrid() {
  return read<GridIndex>("/api/grid");
}

export function getSources() {
  return read<{ stages: SourceStage[] }>("/api/sources");
}

export function getRadar(q: string) {
  return read<{ total: number; hits: RadarHit[] }>(`/api/radar?q=${encodeURIComponent(q)}&limit=40`);
}

export function getDossier(pc4: string, operator: string) {
  const query = new URLSearchParams({ operator });
  return read<Dossier>(`/api/radar/${pc4}?${query}`);
}
