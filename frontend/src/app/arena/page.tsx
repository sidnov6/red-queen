"use client";

import { useMemo, useRef, useEffect } from "react";
import { useCurrentRun } from "@/lib/runStore";
import { useRunState, useEventStream } from "@/lib/api";
import { PageHeader, Panel } from "@/components/ui";
import { RunControl } from "@/components/RunControl";
import { PhasePipeline } from "@/components/PhasePipeline";
import { SchemeCard } from "@/components/SchemeCard";
import type { LoopEvent } from "@/lib/types";
import { motion, AnimatePresence } from "framer-motion";

export default function ArenaPage() {
  const [runId] = useCurrentRun();
  const { state } = useRunState(runId, 1200);
  const { events, connected } = useEventStream(runId);

  const currentPhase = useMemo(() => {
    for (let i = events.length - 1; i >= 0; i--) if (events[i].type === "phase") return events[i].phase as string;
    return undefined;
  }, [events]);

  const records = state?.scheme_records ?? [];
  const curGen = records.length ? Math.max(...records.map((r) => r.generation)) : 0;
  const curSchemes = records.filter((r) => r.generation === curGen).reverse();

  return (
    <div>
      <PageHeader
        kicker="Arena · live generation loop"
        title="Generation in flight"
        sub="Watch one turn of the loop execute phase by phase — schemes generated, compiled into transaction subgraphs, scored by both detector heads, then adjudicated and evolved."
        right={<RunControl status={state?.status} />}
      />

      {!state ? (
        <Panel><div className="text-dim text-[13px] py-10 text-center">Select or launch a run from the controls above.</div></Panel>
      ) : (
        <>
          <Panel className="mb-4" right={
            <span className="flex items-center gap-2 text-[11px] text-faint">
              <span className={`dot ${connected ? "dot-live" : ""}`} style={{ background: connected ? undefined : "#555" }} />
              {connected ? "streaming" : "stream idle"}
            </span>
          } kicker={`generation ${state.generation} · ${state.status ?? ""}`} title="Loop pipeline">
            <PhasePipeline current={currentPhase} />
          </Panel>

          <div className="grid lg:grid-cols-3 gap-4">
            <div className="lg:col-span-2">
              <Panel kicker={`generation ${curGen}`} title={`Schemes under test (${curSchemes.length})`}>
                {curSchemes.length === 0 ? (
                  <div className="text-dim text-[13px] py-8 text-center">Waiting for the first generation…</div>
                ) : (
                  <div className="grid sm:grid-cols-2 gap-3">
                    {curSchemes.map((r, i) => <SchemeCard key={r.scheme_id} r={r} index={i} />)}
                  </div>
                )}
              </Panel>
            </div>
            <EventLog events={events} />
          </div>
        </>
      )}
    </div>
  );
}

function EventLog({ events }: { events: LoopEvent[] }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => { ref.current?.scrollTo({ top: ref.current.scrollHeight, behavior: "smooth" }); }, [events]);
  const shown = events.filter((e) => e.type !== "phase").slice(-60);

  return (
    <Panel kicker="telemetry" title="Event stream">
      <div ref={ref} className="flex flex-col gap-1.5 overflow-y-auto pr-1" style={{ maxHeight: 520 }}>
        <AnimatePresence initial={false}>
          {shown.map((e, i) => (
            <motion.div key={`${e.ts}-${i}`} initial={{ opacity: 0, x: 8 }} animate={{ opacity: 1, x: 0 }}
              className="flex items-start gap-2 text-[11.5px] mono leading-snug">
              <span style={{ color: color(e.type) }}>{glyph(e.type)}</span>
              <span className="text-faint shrink-0">g{e.generation}</span>
              <span className="text-dim">{describe(e)}</span>
            </motion.div>
          ))}
        </AnimatePresence>
        {shown.length === 0 && <div className="text-faint text-[12px] py-6 text-center">No events yet.</div>}
      </div>
    </Panel>
  );
}

function color(t: string) {
  if (t === "promoted") return "var(--amber)";
  if (t === "generation_done") return "var(--green)";
  if (t === "error" || t === "holdout_unavailable") return "var(--crimson)";
  if (t === "bootstrap_done") return "var(--cyan)";
  return "var(--text-faint)";
}
function glyph(t: string) {
  if (t === "promoted") return "★";
  if (t === "generation_done") return "✓";
  if (t === "error" || t === "holdout_unavailable") return "✕";
  if (t === "bootstrap_done") return "◆";
  return "·";
}
function describe(e: LoopEvent): string {
  switch (e.type) {
    case "bootstrap_done": return `bootstrap complete · ${e.n_seed_schemes} seed schemes · embeddings=${e.embed_mode}`;
    case "generated": return `generated ${e.n} candidate schemes`;
    case "promoted": return `promoted ${e.entry_id} — ${e.title}${e.no_precedent ? " (no known precedent!)" : ""}`;
    case "generation_done": return `generation done · ${(e.oscillation as string) ?? ""}`;
    case "holdout_unavailable": return `holdout skipped: ${String(e.error).slice(0, 60)}`;
    case "run_finished": return `run finished · ${e.status}`;
    case "error": return `error: ${e.error}`;
    default: return e.type;
  }
}
