"use client";

import { motion } from "framer-motion";
import { Bar } from "./ui";
import { FAMILY_COLORS, FAMILY_LABELS, type SchemeRecord } from "@/lib/types";
import { ShieldX, ShieldCheck, Sparkles } from "lucide-react";

export function SchemeCard({ r, index = 0 }: { r: SchemeRecord; index?: number }) {
  const color = FAMILY_COLORS[r.family] ?? "var(--text)";
  const gold = r.evaded_both;
  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, delay: Math.min(index * 0.03, 0.3) }}
      className={`panel p-4 panel-hover ${gold ? "glow-amber" : ""}`}>
      <div className="flex items-start justify-between gap-2 mb-3">
        <div className="min-w-0">
          <div className="text-[13.5px] font-semibold truncate">{r.title}</div>
          <div className="flex items-center gap-2 mt-1.5">
            <span className="chip" style={{ color, borderColor: `${color}40` }}>{FAMILY_LABELS[r.family]}</span>
            <span className="text-[10.5px] text-faint mono">{r.persona}</span>
          </div>
        </div>
        {r.promoted && <Sparkles size={16} color="var(--amber)" className="shrink-0" />}
      </div>

      <div className="flex items-center gap-1.5 mb-3">
        <Verdict on={!r.caught_by_a} label="Head A" />
        <Verdict on={!r.caught_by_b} label="Head B" />
        {gold && <span className="chip" style={{ color: "var(--amber)", borderColor: "var(--amber)" }}>evaded both</span>}
      </div>

      <div className="flex flex-col gap-2">
        <Metric label="evasion" v={r.evasion} color="var(--crimson)" />
        <Metric label="novelty" v={r.novelty} color="var(--cyan)" />
        <Metric label="realism" v={r.realism} color="var(--green)" />
      </div>

      <div className="flex items-center justify-between mt-3 text-[10.5px] text-faint mono">
        <span>{r.n_entities} entities · {r.n_flows} flows</span>
        <span>fit {r.fitness.toFixed(2)}</span>
      </div>
    </motion.div>
  );
}

function Verdict({ on, label }: { on: boolean; label: string }) {
  // on == evaded this head
  return (
    <span className="inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[10.5px] mono"
      style={{
        background: on ? "rgba(255,59,107,.10)" : "rgba(44,229,214,.10)",
        color: on ? "var(--crimson)" : "var(--cyan)",
        border: `1px solid ${on ? "rgba(255,59,107,.3)" : "rgba(44,229,214,.3)"}`,
      }}>
      {on ? <ShieldX size={11} /> : <ShieldCheck size={11} />}{label}
    </span>
  );
}

function Metric({ label, v, color }: { label: string; v: number; color: string }) {
  return (
    <div className="flex items-center gap-2.5">
      <span className="text-[10.5px] text-faint w-12 shrink-0">{label}</span>
      <Bar value={v} color={color} />
      <span className="text-[11px] mono tabular w-8 text-right" style={{ color }}>{v.toFixed(2)}</span>
    </div>
  );
}
