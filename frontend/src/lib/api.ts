"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type {
  CodexEntry, LoopEvent, Persona, RunState, RunSummary, Typology,
} from "./types";

// "same-origin" → talk to whatever host served the page (the Hugging Face Space,
// where FastAPI serves both the API and this static frontend). Otherwise use the
// explicit override, or default to the local dev API on :8000.
const _RAW = process.env.NEXT_PUBLIC_API_BASE;
export const API_BASE =
  _RAW === "same-origin"
    ? (typeof window !== "undefined" ? window.location.origin : "")
    : (_RAW || "http://localhost:8000");

export const WS_BASE = API_BASE.replace(/^http/, "ws");

async function j<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

export interface CreateRunRequest {
  generations: number;
  background_nodes: number;
  population_size: number;
  schemes_per_generation: number;
  adversary_backend: string;
  seed: number;
  holdout_eval_every: number;
  head_a_epochs: number;
  finetune_epochs: number;
}

export const api = {
  health: () => j<{ status: string; active_runs: number }>("/api/health"),
  personas: () => j<Persona[]>("/api/personas"),
  typologies: () => j<Typology[]>("/api/typologies"),
  listRuns: () => j<{ runs: RunSummary[]; live: Record<string, unknown> }>("/api/runs"),
  createRun: (req: Partial<CreateRunRequest>) =>
    j<{ run_id: string; status: string }>("/api/runs", {
      method: "POST",
      body: JSON.stringify(req),
    }),
  stopRun: (id: string) =>
    j<{ run_id: string; status: string }>(`/api/runs/${id}/stop`, { method: "POST" }),
  runState: (id: string) => j<RunState>(`/api/runs/${id}/state`),
  codex: (id: string) => j<{ entries: CodexEntry[] }>(`/api/runs/${id}/codex`),
};

/** Polls run state on an interval; also exposes a manual refresh. */
export function useRunState(runId: string | null, intervalMs = 1500) {
  const [state, setState] = useState<RunState | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    if (!runId) return;
    try {
      setState(await api.runState(runId));
      setError(null);
    } catch (e) {
      setError(String(e));
    }
  }, [runId]);

  useEffect(() => {
    if (!runId) return;
    refresh();
    const live = state?.status === "running" || state?.status === "created";
    const id = setInterval(refresh, intervalMs);
    return () => clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [runId, refresh, intervalMs]);

  return { state, error, refresh };
}

/** Subscribes to the live WebSocket event stream for a run. */
export function useEventStream(runId: string | null, max = 220) {
  const [events, setEvents] = useState<LoopEvent[]>([]);
  const [connected, setConnected] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    if (!runId) return;
    setEvents([]);
    const ws = new WebSocket(`${WS_BASE}/api/runs/${runId}/stream`);
    wsRef.current = ws;
    ws.onopen = () => setConnected(true);
    ws.onclose = () => setConnected(false);
    ws.onmessage = (ev) => {
      try {
        const data = JSON.parse(ev.data) as LoopEvent;
        setEvents((prev) => [...prev.slice(-max + 1), data]);
      } catch {
        /* ignore */
      }
    };
    return () => ws.close();
  }, [runId, max]);

  return { events, connected };
}
