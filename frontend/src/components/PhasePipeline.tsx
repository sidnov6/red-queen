"use client";

import { motion } from "framer-motion";

const PHASES = [
  "generate", "compile", "inject", "detect", "adjudicate",
  "promote", "learn", "retest", "holdout", "metrics", "evolve",
];

export function PhasePipeline({ current }: { current?: string }) {
  const idx = current ? PHASES.indexOf(current) : -1;
  return (
    <div className="flex items-center gap-1 flex-wrap">
      {PHASES.map((p, i) => {
        const active = i === idx;
        const done = idx > i;
        return (
          <div key={p} className="flex items-center gap-1">
            <motion.div
              animate={{
                background: active ? "var(--crimson)" : done ? "rgba(44,229,214,.18)" : "rgba(255,255,255,.04)",
                color: active ? "#fff" : done ? "var(--cyan)" : "var(--text-faint)",
              }}
              className="rounded-lg px-2.5 py-1 text-[10.5px] font-semibold mono"
              style={{ border: `1px solid ${active ? "var(--crimson)" : "var(--border)"}` }}>
              {p}
            </motion.div>
            {i < PHASES.length - 1 && (
              <div className="h-px w-2" style={{ background: done ? "var(--cyan)" : "var(--border)" }} />
            )}
          </div>
        );
      })}
    </div>
  );
}
