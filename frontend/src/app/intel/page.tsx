"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { PageHeader, Panel } from "@/components/ui";
import { FAMILY_COLORS, FAMILY_LABELS, type Persona, type Typology } from "@/lib/types";
import { motion } from "framer-motion";
import { Crown, BookText, ShieldAlert } from "lucide-react";

export default function IntelPage() {
  const [personas, setPersonas] = useState<Persona[]>([]);
  const [typologies, setTypologies] = useState<Typology[]>([]);

  useEffect(() => {
    api.personas().then(setPersonas).catch(() => {});
    api.typologies().then(setTypologies).catch(() => {});
  }, []);

  return (
    <div>
      <PageHeader
        kicker="Intel · adversary & grounding"
        title="Personas & Knowledge Base"
        sub="The adversary population is a roster of personas, each specialising in a typology family and grounded — via RAG — in real published patterns. The same corpus grounds the referee's realism judgement, keeping inventions plausible rather than simulator exploits."
      />

      <div className="grid lg:grid-cols-2 gap-6">
        <section>
          <div className="kicker mb-3 flex items-center gap-2"><Crown size={13} /> Adversary population</div>
          <div className="grid sm:grid-cols-2 gap-3">
            {personas.map((p, i) => {
              const color = FAMILY_COLORS[p.family] ?? "var(--text)";
              return (
                <motion.div key={p.name} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: i * 0.05 }} className="panel panel-hover p-4">
                  <div className="flex items-center gap-2.5 mb-2">
                    <span className="grid place-items-center h-8 w-8 rounded-lg font-bold text-[13px] mono"
                      style={{ background: `${color}1a`, color, border: `1px solid ${color}40` }}>
                      {p.name[0]}
                    </span>
                    <div>
                      <div className="text-[14px] font-semibold leading-none">{p.name}</div>
                      <div className="text-[10.5px] mt-1" style={{ color }}>{FAMILY_LABELS[p.family]}</div>
                    </div>
                  </div>
                  <p className="text-[12px] text-dim leading-relaxed mb-3">{p.blurb}</p>
                  <div className="flex flex-wrap gap-1.5">
                    {p.tactics.slice(0, 4).map((t) => (
                      <span key={t} className="chip">{t.replace(/_/g, " ")}</span>
                    ))}
                  </div>
                </motion.div>
              );
            })}
          </div>
        </section>

        <section>
          <div className="kicker mb-3 flex items-center gap-2"><BookText size={13} /> RAG grounding corpus</div>
          <div className="flex flex-col gap-2.5">
            {typologies.map((t, i) => {
              const color = FAMILY_COLORS[t.family] ?? "var(--text)";
              return (
                <motion.div key={t.id} initial={{ opacity: 0, x: 8 }} animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: i * 0.03 }} className="panel panel-hover p-4">
                  <div className="flex items-start justify-between gap-3 mb-1.5">
                    <div className="text-[13.5px] font-semibold">{t.title}</div>
                    <span className="chip shrink-0" style={{ color, borderColor: `${color}40` }}>
                      {FAMILY_LABELS[t.family]}
                    </span>
                  </div>
                  <p className="text-[12px] text-dim leading-relaxed">{t.text}</p>
                  <div className="text-[10.5px] text-faint mono mt-2">{t.reference}</div>
                </motion.div>
              );
            })}
          </div>
        </section>
      </div>

      <Panel className="mt-6" kicker="Responsible use" title="Defensive research, by construction">
        <div className="flex gap-3 items-start">
          <ShieldAlert size={18} color="var(--amber)" className="shrink-0 mt-0.5" />
          <p className="text-[12.5px] text-dim leading-relaxed">
            RED QUEEN operates entirely on <b>synthetic transaction graphs in a sandbox</b> and produces
            <b> detection signatures</b>, not operational instructions. Generated schemes are kept at the
            typology / pattern level — structure and red-flag signature only — never step-by-step playbooks.
            The corpus above is paraphrased from public FATF / OFAC / EU-AMLD materials.
          </p>
        </div>
      </Panel>
    </div>
  );
}
