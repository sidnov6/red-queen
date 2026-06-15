"use client";

import { useCurrentRun } from "@/lib/runStore";
import { useRunState } from "@/lib/api";
import { PageHeader, Stat, Panel, VerdictBadge } from "@/components/ui";
import { RunControl } from "@/components/RunControl";
import { LineChart, type Series } from "@/components/charts/LineChart";
import { Crown, TrendingDown, ShieldCheck, Sparkles } from "lucide-react";
import { motion } from "framer-motion";
import { FAMILY_COLORS, FAMILY_LABELS } from "@/lib/types";

export default function CommandPage() {
  const [runId] = useCurrentRun();
  const { state } = useRunState(runId);

  const h = state?.history ?? [];
  const last = h[h.length - 1];
  const xs = h.map((m) => m.generation);
  const lastPrAuc = [...h].reverse().find((m) => !Number.isNaN(m.holdout_pr_auc))?.holdout_pr_auc;

  const nn = (v: number) => (v === undefined || v === null || Number.isNaN(v) ? null : v);

  const duel: Series[] = [
    { key: "evasion", label: "Adversary evasion pressure", color: "var(--crimson)",
      values: h.map((m) => m.evasion_pressure), area: true },
    { key: "catch", label: "Detector catch rate", color: "var(--cyan)",
      values: h.map((m) => m.catch_rate) },
  ];

  const learning: Series[] = [
    { key: "codex", label: "Codex entries", color: "var(--amber)",
      values: h.map((m) => m.codex_size), area: true },
  ];
  const maxCodex = Math.max(4, ...h.map((m) => m.codex_size));

  const anchor: Series[] = [
    { key: "prauc", label: "Holdout PR-AUC (real Elliptic)", color: "var(--violet)",
      values: h.map((m) => nn(m.holdout_pr_auc)) },
    { key: "novelty", label: "Mean novelty", color: "var(--cyan)", values: h.map((m) => m.mean_novelty), dashed: true },
    { key: "realism", label: "Mean realism", color: "var(--green)", values: h.map((m) => m.mean_realism), dashed: true },
  ];

  const promoMarkers = h.filter((m) => m.n_promoted > 0).map((m) => ({ x: h.indexOf(m), color: "var(--amber)" }));
  const promotions = (state?.scheme_records ?? []).filter((r) => r.promoted).slice(-8).reverse();

  return (
    <div>
      <PageHeader
        kicker="Command · co-evolutionary control"
        title="The Red Queen Loop"
        sub="An adversarial population invents novel laundering schemes; a two-headed graph detector learns to catch them. Over generations the time-to-detection of new schemes falls while the adversary keeps finding fresh evasions — a sustained oscillation, not a winner."
        right={<RunControl status={state?.status} />}
      />

      {!state ? <EmptyState /> : (
        <>
          <div className="flex flex-wrap items-center gap-3 mb-5">
            <VerdictBadge verdict={state.oscillation?.verdict ?? "—"} />
            <span className="chip">gen {state.generation}</span>
            <span className="chip">engine: {state.adversary_backend}</span>
            <span className="chip">embeddings: {state.embed_mode}</span>
            {state.status && (
              <span className="chip" style={{ color: state.status === "running" ? "var(--green)" : undefined }}>
                {state.status === "running" && <span className="dot dot-live mr-1.5" />}{state.status}
              </span>
            )}
          </div>

          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-4">
            <Stat label="Evasion pressure" value={(last?.evasion_pressure ?? 0).toFixed(2)} color="var(--crimson)"
              hint="multi-objective evasion · should oscillate" delay={0} />
            <Stat label="Codex typologies" value={last?.codex_size ?? 0} color="var(--amber)"
              hint={`${state.codex_summary?.n_no_precedent ?? 0} with no known precedent`} delay={0.05} />
            <Stat label="Holdout PR-AUC"
              value={lastPrAuc !== undefined ? lastPrAuc.toFixed(3) : "—"}
              color="var(--violet)" hint="frozen real Elliptic · anti-overfit anchor" delay={0.1} />
            <Stat label="Sign changes" value={state.oscillation?.sign_changes ?? 0} color="var(--green)"
              hint={`amplitude ${(state.oscillation?.amplitude ?? 0).toFixed(2)}`} delay={0.15} />
          </div>

          <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}>
            <Panel kicker="The proof — adversary vs detector" title="Evasion / detection oscillation"
              right={<span className="text-[11px] text-faint hidden sm:block">a flat line at 0 or 1 means one side collapsed</span>}>
              <LineChart series={duel} xLabels={xs} height={300} markers={promoMarkers}
                bands={[
                  { from: 0.95, to: 1, color: "var(--crimson)", label: "adversary dominates" },
                  { from: 0, to: 0.05, color: "var(--cyan)", label: "detector dominates" },
                ]}
                formatY={(v) => v.toFixed(1)} xTitle="generation" />
            </Panel>
          </motion.div>

          <div className="grid lg:grid-cols-2 gap-4 mt-4">
            <Panel kicker="Value output" title="Typology Codex growth">
              <LineChart series={learning} xLabels={xs} height={210} yMin={0} yMax={maxCodex}
                formatY={(v) => Math.round(v).toString()} xTitle="generation" />
            </Panel>
            <Panel kicker="Validity" title="Real-data anchor & objective balance">
              <LineChart series={anchor} xLabels={xs} height={210} formatY={(v) => v.toFixed(2)} xTitle="generation" />
            </Panel>
          </div>

          <div className="grid lg:grid-cols-3 gap-4 mt-4">
            <Panel kicker="Recently promoted" title="New typologies → Codex" className="lg:col-span-2">
              {promotions.length === 0 ? (
                <div className="text-dim text-[13px] py-6 text-center">
                  No promotions yet — the referee is gating for novelty + realism + evasion.
                </div>
              ) : (
                <div className="flex flex-col gap-2">
                  {promotions.map((r) => (
                    <motion.div key={r.scheme_id} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }}
                      className="flex items-center gap-3 rounded-xl px-3 py-2.5"
                      style={{ background: "rgba(255,255,255,.02)", border: "1px solid var(--border)" }}>
                      <Sparkles size={15} color="var(--amber)" />
                      <span className="text-[13px] font-medium flex-1 truncate">{r.title}</span>
                      <span className="chip" style={{ color: FAMILY_COLORS[r.family], borderColor: `${FAMILY_COLORS[r.family]}40` }}>
                        {FAMILY_LABELS[r.family]}
                      </span>
                      <span className="text-[11px] text-faint mono">gen {r.generation}</span>
                    </motion.div>
                  ))}
                </div>
              )}
            </Panel>
            <Panel kicker="How to read it" title="The invariant">
              <ul className="text-[12.5px] text-dim leading-relaxed flex flex-col gap-2.5">
                <li className="flex gap-2"><Crown size={15} color="var(--crimson)" className="shrink-0 mt-0.5" />
                  The <b style={{ color: "var(--crimson)" }}>crimson</b> curve is how well novel schemes evade. It should keep bouncing.</li>
                <li className="flex gap-2"><ShieldCheck size={15} color="var(--cyan)" className="shrink-0 mt-0.5" />
                  The <b style={{ color: "var(--cyan)" }}>cyan</b> curve is the detector catching up each generation.</li>
                <li className="flex gap-2"><TrendingDown size={15} color="var(--violet)" className="shrink-0 mt-0.5" />
                  PR-AUC on the frozen real holdout must <b>not</b> degrade — proof we aren&apos;t just gaming the sim.</li>
              </ul>
            </Panel>
          </div>
        </>
      )}
    </div>
  );
}

function EmptyState() {
  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}
      className="panel p-12 grid place-items-center text-center" style={{ minHeight: 360 }}>
      <div className="grid place-items-center h-16 w-16 rounded-2xl glow-crimson mb-5"
        style={{ background: "linear-gradient(150deg,#ff3b6b,#7a1030)" }}>
        <Crown size={30} color="#fff" />
      </div>
      <h2 className="text-[22px] font-bold tracking-tight mb-2">Launch a simulation</h2>
      <p className="text-dim text-[13.5px] max-w-md leading-relaxed mb-1">
        Start a new run, or pick an existing one, from the controls in the top-right.
        Each generation the adversary invents schemes, the detector scores them, the
        referee adjudicates, and survivors evolve.
      </p>
      <p className="text-faint text-[12px] mt-2">
        Make sure the engine is running: <span className="mono">python scripts/run.py serve</span>
      </p>
    </motion.div>
  );
}
