"use client";

import { useEffect, useState } from "react";
import { Play, Square, Plus, ChevronDown } from "lucide-react";
import { api } from "@/lib/api";
import { useCurrentRun } from "@/lib/runStore";
import type { RunSummary } from "@/lib/types";

const DEFAULTS = {
  generations: 24,
  background_nodes: 4000,
  population_size: 8,
  schemes_per_generation: 8,
  adversary_backend: "mock",
  seed: 1337,
  holdout_eval_every: 4,
  head_a_epochs: 30,
  finetune_epochs: 8,
};

export function RunControl({ status }: { status?: string }) {
  const [runId, setRunId] = useCurrentRun();
  const [cfg, setCfg] = useState(DEFAULTS);
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [err, setErr] = useState<string | null>(null);

  const loadRuns = () => api.listRuns().then((r) => setRuns(r.runs)).catch(() => {});
  useEffect(() => { loadRuns(); const id = setInterval(loadRuns, 4000); return () => clearInterval(id); }, []);

  const running = status === "running" || status === "created";

  const start = async () => {
    setBusy(true); setErr(null);
    try {
      const { run_id } = await api.createRun(cfg);
      setRunId(run_id);
      setOpen(false);
    } catch (e) {
      setErr("Could not reach the engine. Is the API running on :8000?");
    } finally { setBusy(false); }
  };

  const stop = async () => { if (runId) { await api.stopRun(runId).catch(() => {}); } };

  return (
    <div className="flex flex-col items-end gap-2">
      <div className="flex items-center gap-2">
        <div className="relative">
          <select
            value={runId || ""}
            onChange={(e) => setRunId(e.target.value || null)}
            className="appearance-none btn pr-9 text-[12.5px] mono"
            style={{ minWidth: 200 }}>
            <option value="">— select run —</option>
            {runs.map((r) => (
              <option key={r.run_id} value={r.run_id}>
                {r.run_id} · g{r.generation} · {r.codex_size} codex
              </option>
            ))}
          </select>
          <ChevronDown size={14} className="absolute right-3 top-1/2 -translate-y-1/2 pointer-events-none text-dim" />
        </div>

        {running ? (
          <button className="btn" onClick={stop} style={{ borderColor: "var(--crimson)" }}>
            <Square size={14} color="var(--crimson)" /> Stop
          </button>
        ) : (
          <button className="btn btn-primary" onClick={() => setOpen((o) => !o)}>
            <Plus size={15} /> New run
          </button>
        )}
      </div>

      {open && !running && (
        <div className="panel p-4 w-[320px] rise" style={{ background: "var(--panel-solid)" }}>
          <div className="kicker mb-3">Configure simulation</div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Generations" v={cfg.generations} set={(v) => setCfg({ ...cfg, generations: v })} />
            <Field label="Population" v={cfg.population_size}
              set={(v) => setCfg({ ...cfg, population_size: v, schemes_per_generation: v })} />
            <Field label="Background nodes" v={cfg.background_nodes} step={500}
              set={(v) => setCfg({ ...cfg, background_nodes: v })} />
            <Field label="Holdout every" v={cfg.holdout_eval_every}
              set={(v) => setCfg({ ...cfg, holdout_eval_every: v })} />
            <Field label="Init epochs" v={cfg.head_a_epochs}
              set={(v) => setCfg({ ...cfg, head_a_epochs: v })} />
            <Field label="Seed" v={cfg.seed} set={(v) => setCfg({ ...cfg, seed: v })} />
          </div>
          <div className="mt-3">
            <div className="kicker mb-1.5">Adversary engine</div>
            <div className="flex gap-2">
              {["mock", "anthropic"].map((b) => (
                <button key={b} onClick={() => setCfg({ ...cfg, adversary_backend: b })}
                  className="chip" style={{
                    borderColor: cfg.adversary_backend === b ? "var(--crimson)" : "var(--border)",
                    color: cfg.adversary_backend === b ? "var(--crimson)" : "var(--text-dim)",
                  }}>
                  {b === "mock" ? "deterministic" : "claude (needs key)"}
                </button>
              ))}
            </div>
          </div>
          <button className="btn btn-primary w-full mt-4 justify-center" onClick={start} disabled={busy}>
            <Play size={14} /> {busy ? "launching…" : "Launch simulation"}
          </button>
          {err && <div className="text-[11px] mt-2" style={{ color: "var(--crimson)" }}>{err}</div>}
        </div>
      )}
    </div>
  );
}

function Field({ label, v, set, step = 1 }: { label: string; v: number; set: (v: number) => void; step?: number }) {
  return (
    <label className="block">
      <span className="text-[10.5px] text-faint">{label}</span>
      <input type="number" value={v} step={step}
        onChange={(e) => set(Number(e.target.value))}
        className="w-full mt-1 rounded-lg px-2.5 py-1.5 text-[13px] mono"
        style={{ background: "rgba(255,255,255,.04)", border: "1px solid var(--border)", color: "var(--text)" }} />
    </label>
  );
}
