"use client";

import { motion } from "framer-motion";
import type { ReactNode } from "react";

export function PageHeader({ kicker, title, sub, right }: {
  kicker: string; title: string; sub?: string; right?: ReactNode;
}) {
  return (
    <div className="flex items-end justify-between gap-4 mb-7">
      <div>
        <div className="kicker mb-2">{kicker}</div>
        <h1 className="text-[28px] md:text-[34px] font-bold tracking-tight leading-none grad-text">
          {title}
        </h1>
        {sub && <p className="text-dim text-[13.5px] mt-2.5 max-w-2xl leading-relaxed">{sub}</p>}
      </div>
      {right && <div className="shrink-0">{right}</div>}
    </div>
  );
}

export function Stat({ label, value, unit, color = "var(--text)", hint, delay = 0 }: {
  label: string; value: ReactNode; unit?: string; color?: string; hint?: string; delay?: number;
}) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, delay }}
      className="panel panel-hover p-4">
      <div className="kicker mb-2.5">{label}</div>
      <div className="flex items-baseline gap-1.5">
        <span className="text-[26px] font-bold tracking-tight mono tabular" style={{ color }}>
          {value}
        </span>
        {unit && <span className="text-[12px] text-faint mono">{unit}</span>}
      </div>
      {hint && <div className="text-[11px] text-faint mt-1.5 leading-snug">{hint}</div>}
    </motion.div>
  );
}

export function Panel({ children, className = "", title, kicker, right }: {
  children: ReactNode; className?: string; title?: string; kicker?: string; right?: ReactNode;
}) {
  return (
    <div className={`panel p-5 ${className}`}>
      {(title || kicker || right) && (
        <div className="flex items-center justify-between mb-4">
          <div>
            {kicker && <div className="kicker mb-1">{kicker}</div>}
            {title && <div className="text-[15px] font-semibold tracking-tight">{title}</div>}
          </div>
          {right}
        </div>
      )}
      {children}
    </div>
  );
}

export function Bar({ value, color, height = 5 }: { value: number; color: string; height?: number }) {
  return (
    <div className="w-full rounded-full overflow-hidden" style={{ height, background: "rgba(255,255,255,.07)" }}>
      <motion.div initial={{ width: 0 }} animate={{ width: `${Math.max(0, Math.min(1, value)) * 100}%` }}
        transition={{ duration: 0.6, ease: "easeOut" }}
        style={{ height: "100%", background: color, borderRadius: 999 }} />
    </div>
  );
}

export function VerdictBadge({ verdict }: { verdict: string }) {
  const isRedQueen = verdict.startsWith("RED QUEEN");
  const isCollapse = verdict.startsWith("COLLAPSE");
  const color = isRedQueen ? "var(--green)" : isCollapse ? "var(--crimson)" : "var(--amber)";
  return (
    <div className="inline-flex items-center gap-2.5 rounded-full px-3.5 py-1.5"
      style={{ border: `1px solid ${color}40`, background: `${color}12` }}>
      <span className="dot" style={{ background: color, boxShadow: `0 0 10px ${color}` }} />
      <span className="text-[12.5px] font-semibold" style={{ color }}>{verdict}</span>
    </div>
  );
}
