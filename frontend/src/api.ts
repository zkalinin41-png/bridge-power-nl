import type { Area, Assumption, ConfigureResult, SourceStage } from "./types";

export type StepEvent = {
  index: number;
  kind: string;
  summary: string;
  tool: string | null;
};

async function read<T>(path: string): Promise<T> {
  const response = await fetch(path);
  if (!response.ok) throw new Error(await detail(response));
  return response.json() as Promise<T>;
}

async function detail(response: Response) {
  try {
    const body = (await response.json()) as { detail?: string };
    return body.detail || response.statusText;
  } catch {
    return response.statusText;
  }
}

export function getMeta() {
  return read<{ assumptions: Assumption[]; attribution: string; can: string[]; cannot: string[] }>("/api/meta");
}

export function getAreas(q = "") {
  return read<Area[]>(`/api/areas?q=${encodeURIComponent(q)}`);
}

export function getSources() {
  return read<{ stages: SourceStage[] }>("/api/sources");
}

export async function streamRun(
  body: Record<string, unknown>,
  handlers: {
    onStart: (runId: string) => void;
    onStep: (step: StepEvent) => void;
    onResult: (result: ConfigureResult) => void;
    onCancel: () => void;
    onError: (message: string) => void;
  },
  signal: AbortSignal,
) {
  const response = await fetch("/api/runs/stream", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
  if (!response.ok || !response.body) {
    handlers.onError(await detail(response));
    return;
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let runId = "";
  while (true) {
    const chunk = await reader.read();
    if (chunk.done) break;
    buffer += decoder.decode(chunk.value, { stream: true });
    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() ?? "";
    for (const block of blocks) {
      const event = /event: (.+)/.exec(block)?.[1];
      const data = /data: (.+)/.exec(block)?.[1];
      if (!event || !data) continue;
      const payload = JSON.parse(data) as Record<string, unknown>;
      if (event === "start") {
        runId = String(payload.run_id);
        handlers.onStart(runId);
      } else if (event === "step") handlers.onStep(payload as unknown as StepEvent);
      else if (event === "result") handlers.onResult(payload as unknown as ConfigureResult);
      else if (event === "cancelled") handlers.onCancel();
      else if (event === "error") handlers.onError(String(payload.message ?? "The run failed."));
    }
  }
}

export function cancelRun(runId: string) {
  return fetch(`/api/runs/${runId}/cancel`, { method: "POST" });
}
