"""Referee / Adjudicator (Component 5/6).

The adult in the room. For each scheme it computes a multi-objective fitness:

    fitness = w_e·evasion + w_n·novelty + w_r·realism

  • evasion  — from the detector verdict (1.0 evaded both heads, 0.5 evaded one).
  • novelty  — cosine distance to the nearest *known* scheme embedding (Codex +
               this generation), i.e. novelty search.
  • realism  — how closely the scheme resembles a real typology in the RAG corpus,
               combined with structural-plausibility checks. The realism floor is
               the reward-hack gate: a scheme that resembles nothing real is
               flagged as a probable simulator exploit, not a laundering pattern.

Backend is mock (RAG-grounded heuristic) by default, swappable to Anthropic for
LLM-judged realism prose.
"""
from __future__ import annotations

import numpy as np

from ..config import RefereeConfig
from ..rag.knowledge import KnowledgeBase
from ..schemas import DetectionResult, Fitness, ObfuscationTactic, SchemeSpec
from ..typology import embed_scheme
from ..rag.embeddings import cosine


class Referee:
    def __init__(self, cfg: RefereeConfig, kb: KnowledgeBase):
        self.cfg = cfg
        self.kb = kb

    # ------------------------------------------------------------------ #
    #  Sub-scores
    # ------------------------------------------------------------------ #
    @staticmethod
    def evasion_score(det: DetectionResult) -> float:
        if det.evaded_both:
            return 1.0
        if not (det.caught_by_a and det.caught_by_b):
            return 0.5            # evaded exactly one head → partial credit
        return 0.0

    def novelty_score(self, spec: SchemeSpec, known_embeddings: list[np.ndarray],
                      embedding: np.ndarray | None = None) -> float:
        """Cosine distance to the nearest known scheme; 1.0 if nothing known yet."""
        emb = embedding if embedding is not None else embed_scheme(spec)
        if not known_embeddings:
            return 1.0
        sims = [cosine(emb, k) for k in known_embeddings]
        nearest = max(sims) if sims else 0.0
        return float(np.clip(1.0 - nearest, 0.0, 1.0))

    def realism_score(self, spec: SchemeSpec, embedding: np.ndarray | None = None) -> tuple[float, str]:
        """RAG-grounded realism + structural plausibility. Returns (score, note)."""
        emb = embedding if embedding is not None else embed_scheme(spec)
        precedent, sim = self.kb.nearest(emb)
        # map corpus similarity (typically 0.1–0.7) into a realism prior
        rag_realism = float(np.clip((sim - 0.05) / 0.55, 0.0, 1.0))

        # structural plausibility checks — catch degenerate simulator exploits
        plaus = 1.0
        notes = []
        if spec.n_entities < 3:
            plaus -= 0.3; notes.append("too few entities")
        # absurd fan: one node connected to everything with no internal structure
        out_deg = {}
        for f in spec.flows:
            out_deg[f.src] = out_deg.get(f.src, 0) + 1
        if out_deg and max(out_deg.values()) > 0.95 * spec.n_entities and spec.n_entities > 5:
            plaus -= 0.2; notes.append("degenerate star topology")
        # no obfuscation tactic at all is implausible for an evasive scheme
        if not spec.obfuscation_tactics:
            plaus -= 0.3; notes.append("no obfuscation")
        # a real scheme usually mixes >1 tactic at higher sophistication
        if len(spec.obfuscation_tactics) >= 2:
            plaus += 0.05
        plaus = float(np.clip(plaus, 0.0, 1.0))

        realism = float(np.clip(0.6 * rag_realism + 0.4 * plaus, 0.0, 1.0))
        note = f"nearest='{precedent['title']}' sim={sim:.2f}" + (
            f"; {', '.join(notes)}" if notes else "")
        return realism, note

    # ------------------------------------------------------------------ #
    #  Adjudicate
    # ------------------------------------------------------------------ #
    def adjudicate(self, spec: SchemeSpec, det: DetectionResult,
                   known_embeddings: list[np.ndarray]) -> Fitness:
        emb = embed_scheme(spec)
        evasion = self.evasion_score(det)
        novelty = self.novelty_score(spec, known_embeddings, emb)
        realism, note = self.realism_score(spec, emb)

        total = (self.cfg.w_evasion * evasion
                 + self.cfg.w_novelty * novelty
                 + self.cfg.w_realism * realism)
        is_hack = realism < self.cfg.realism_floor and evasion > 0.4
        if is_hack:
            total *= 0.4          # penalise suspected simulator exploits
            note += " | REWARD-HACK SUSPECTED"

        return Fitness(
            scheme_id=spec.scheme_id, evasion=evasion, novelty=novelty,
            realism=realism, total=float(total), is_reward_hack=is_hack, notes=note,
        )

    # ------------------------------------------------------------------ #
    #  Promotion gate → Codex
    # ------------------------------------------------------------------ #
    def should_promote(self, fit: Fitness) -> bool:
        return (
            not fit.is_reward_hack
            and fit.evasion >= self.cfg.promote_evasion_min
            and fit.novelty >= self.cfg.promote_novelty_min
            and fit.realism >= self.cfg.promote_realism_min
        )
