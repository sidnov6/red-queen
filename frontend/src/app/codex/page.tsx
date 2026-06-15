"use client";

import { useEffect, useState } from "react";
import { useCurrentRun } from "@/lib/runStore";
import { api } from "@/lib/api";
import { PageHeader, Panel } from "@/components/ui";
import { RunControl } from "@/components/RunControl";
import { CodexEntry, FAMILY_COLORS, FAMILY_LABELS } from "@/lib/types";
import { motion, AnimatePresence } from "framer-motion";
import { X, BookMarked, ShieldCheck, GitBranch, FileSearch } from "lucide-react";

export default function CodexPage() {
  const [runId] = useCurrentRun();
  const [entries, setEntries] = useState<CodexEntry[]>([]);
  const [sel, setSel] = useState<CodexEntry | null>(null);
  const [filter, setFilter] = useState<string>("all");

  useEffect(() => {
    if (!runId) return;
    const load = () => api.codex(runId).then((d) => setEntries(d.entries)).catch(() => {});
    load();
    const id = setInterval(load, 2500);
    return () => clearInterval(id);
  }, [runId]);

  const families = Array.from(new Set(entries.map((e) => e.spec.typology_family)));
  const shown = filter === "all" ? entries : entries.filter((e) => e.spec.typology_family === filter);
  const noPrec = entries.filter((e) => e.closest_precedent === "no known precedent").length;

  return (
    <div>
      <PageHeader
        kicker="Codex · the value output"
        title="Typology Codex"
        sub="A persistent catalogue of discovered typologies that were simultaneously novel, realistic and initially evasive — each with the detection signature the hardened detector now keys on. This is the artefact a compliance team would actually use."
        right={<RunControl />}
      />

      {!runId ? (
        <Panel><div className="text-dim text-[13px] py-10 text-center">Select or launch a run.</div></Panel>
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-3 mb-5">
            <span className="chip" style={{ color: "var(--amber)", borderColor: "var(--amber)" }}>
              <BookMarked size={11} className="inline mr-1" />{entries.length} typologies
            </span>
            {noPrec > 0 && (
              <span className="chip" style={{ color: "var(--crimson)", borderColor: "var(--crimson)" }}>
                {noPrec} with no known precedent
              </span>
            )}
            <div className="flex gap-1.5 ml-auto flex-wrap">
              <FilterChip label="all" active={filter === "all"} onClick={() => setFilter("all")} />
              {families.map((f) => (
                <FilterChip key={f} label={FAMILY_LABELS[f] ?? f} active={filter === f}
                  color={FAMILY_COLORS[f]} onClick={() => setFilter(f)} />
              ))}
            </div>
          </div>

          {shown.length === 0 ? (
            <Panel><div className="text-dim text-[13px] py-12 text-center">
              No Codex entries yet — they appear when a scheme clears the referee&apos;s novelty + realism + evasion gate.
            </div></Panel>
          ) : (
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {shown.map((e, i) => <CodexCard key={e.scheme_id} e={e} index={i} onClick={() => setSel(e)} />)}
            </div>
          )}
        </>
      )}

      <AnimatePresence>{sel && <Drawer e={sel} onClose={() => setSel(null)} />}</AnimatePresence>
    </div>
  );
}

function FilterChip({ label, active, color = "var(--text)", onClick }: {
  label: string; active: boolean; color?: string; onClick: () => void;
}) {
  return (
    <button onClick={onClick} className="chip"
      style={{ borderColor: active ? color : "var(--border)", color: active ? color : "var(--text-dim)",
        background: active ? `${color}12` : "rgba(255,255,255,.02)" }}>
      {label}
    </button>
  );
}

function CodexCard({ e, index, onClick }: { e: CodexEntry; index: number; onClick: () => void }) {
  const color = FAMILY_COLORS[e.spec.typology_family] ?? "var(--text)";
  const noPrec = e.closest_precedent === "no known precedent";
  const evadedGens = e.evasion_history.filter(Boolean).length;
  return (
    <motion.button
      initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: Math.min(index * 0.04, 0.4) }}
      onClick={onClick}
      className={`panel panel-hover p-5 text-left ${noPrec ? "glow-crimson" : ""}`}>
      <div className="flex items-center justify-between mb-3">
        <span className="text-[18px] font-bold mono" style={{ color }}>{e.entry_id}</span>
        <span className="chip" style={{ color, borderColor: `${color}40` }}>{FAMILY_LABELS[e.spec.typology_family]}</span>
      </div>
      <div className="text-[14px] font-semibold mb-1.5 leading-snug">{e.spec.title}</div>
      <div className="text-[11.5px] text-dim leading-relaxed line-clamp-2 mb-3" style={{
        display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical", overflow: "hidden" }}>
        {e.narrative}
      </div>
      <div className="flex items-center justify-between text-[10.5px] mono text-faint pt-3"
        style={{ borderTop: "1px solid var(--border)" }}>
        <span>{noPrec ? <span style={{ color: "var(--crimson)" }}>no precedent</span> : "has precedent"}</span>
        <span>evaded {evadedGens}g · recall {(e.recall_now * 100).toFixed(0)}%</span>
      </div>
    </motion.button>
  );
}

function Drawer({ e, onClose }: { e: CodexEntry; onClose: () => void }) {
  const color = FAMILY_COLORS[e.spec.typology_family] ?? "var(--text)";
  const noPrec = e.closest_precedent === "no known precedent";
  return (
    <>
      <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
        onClick={onClose} className="fixed inset-0 z-40" style={{ background: "rgba(0,0,0,.6)", backdropFilter: "blur(3px)" }} />
      <motion.div initial={{ x: "100%" }} animate={{ x: 0 }} exit={{ x: "100%" }}
        transition={{ type: "spring", damping: 30, stiffness: 280 }}
        className="fixed right-0 inset-y-0 z-50 w-full max-w-[560px] overflow-y-auto"
        style={{ background: "var(--bg-2)", borderLeft: "1px solid var(--border-strong)" }}>
        <div className="sticky top-0 z-10 flex items-center justify-between px-6 py-4"
          style={{ background: "var(--bg-2)", borderBottom: "1px solid var(--border)" }}>
          <div className="flex items-center gap-3">
            <span className="text-[22px] font-bold mono" style={{ color }}>{e.entry_id}</span>
            <span className="chip" style={{ color, borderColor: `${color}40` }}>{FAMILY_LABELS[e.spec.typology_family]}</span>
          </div>
          <button onClick={onClose} className="btn" style={{ padding: 8 }}><X size={16} /></button>
        </div>

        <div className="px-6 py-5 flex flex-col gap-5">
          <h2 className="text-[20px] font-bold tracking-tight leading-tight">{e.spec.title}</h2>

          <Section icon={<FileSearch size={14} />} title="Narrative">
            <p className="text-[13px] text-dim leading-relaxed">{e.narrative}</p>
          </Section>

          <Section icon={<ShieldCheck size={14} />} title="Detection rule">
            <p className="text-[13px] leading-relaxed" style={{ color: "var(--cyan-soft)" }}>{e.detection_rule}</p>
          </Section>

          <div className="grid grid-cols-2 gap-3">
            <Mini label="Closest precedent" value={e.closest_precedent}
              color={noPrec ? "var(--crimson)" : "var(--text)"} />
            <Mini label="Precedent distance" value={e.precedent_distance.toFixed(2)} />
            <Mini label="Discovered" value={`generation ${e.generation_discovered}`} />
            <Mini label="Current recall" value={`${(e.recall_now * 100).toFixed(0)}%`} color="var(--green)" />
          </div>

          <Section icon={<GitBranch size={14} />} title={`Structure · ${e.spec.entities.length} entities, ${e.spec.flows.length} flows`}>
            <div className="flex flex-wrap gap-1.5 mb-3">
              {e.spec.obfuscation_tactics.map((t) => (
                <span key={t} className="chip">{t.replace(/_/g, " ")}</span>
              ))}
            </div>
            <div className="flex flex-wrap gap-1.5">
              {Array.from(new Set(e.spec.entities.map((en) => en.type))).map((t) => (
                <span key={t} className="chip" style={{ color: "var(--text-dim)" }}>
                  {e.spec.entities.filter((en) => en.type === t).length}× {t.replace(/_/g, " ")}
                </span>
              ))}
            </div>
          </Section>

          <Section title="Provenance — evasion history">
            <div className="flex items-center gap-1">
              {e.evasion_history.map((ev, i) => (
                <span key={i} title={`gen ${e.generation_discovered + i}`}
                  className="h-6 flex-1 rounded"
                  style={{ background: ev ? "var(--crimson)" : "rgba(44,229,214,.3)", minWidth: 6 }} />
              ))}
            </div>
            <div className="flex justify-between text-[10px] text-faint mono mt-1.5">
              <span>discovered</span><span>now</span>
            </div>
            <p className="text-[11px] text-faint mt-2">
              Crimson = evaded both heads that generation; cyan = caught. The bar going cyan is the
              detector learning this typology.
            </p>
          </Section>
        </div>
      </motion.div>
    </>
  );
}

function Section({ icon, title, children }: { icon?: React.ReactNode; title: string; children: React.ReactNode }) {
  return (
    <div>
      <div className="kicker mb-2 flex items-center gap-2">{icon}{title}</div>
      {children}
    </div>
  );
}
function Mini({ label, value, color = "var(--text)" }: { label: string; value: string; color?: string }) {
  return (
    <div className="panel p-3">
      <div className="text-[10px] text-faint mb-1">{label}</div>
      <div className="text-[12.5px] font-medium leading-snug" style={{ color }}>{value}</div>
    </div>
  );
}
