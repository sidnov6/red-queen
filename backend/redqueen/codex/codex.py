"""Typology Codex (Component 7) — the value output.

A persistent catalogue of discovered typologies that are simultaneously novel,
realistic and were initially evasive. Each entry records the scheme, its graph
signature (typology embedding), a regulator-readable narrative, the detection
rule the hardened detector now keys on, the closest real precedent (or "no known
precedent" — the exciting ones), and full provenance/evasion history.

Persisted as JSONL so it survives restarts and can be browsed in the dashboard.
The codex embeddings also serve as the "known" set for novelty search.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from ..config import CODEX_DIR
from ..explain import reporting
from ..rag.knowledge import KnowledgeBase
from ..schemas import CodexEntry, DetectionResult, Fitness, SchemeSpec
from ..typology import embed_scheme


class TypologyCodex:
    def __init__(self, kb: KnowledgeBase, path: Path | None = None):
        self.kb = kb
        self.path = path or (CODEX_DIR / "codex.jsonl")
        self.entries: list[CodexEntry] = []
        self._embeddings: list[np.ndarray] = []
        self._by_scheme: dict[str, int] = {}
        self.load()

    # ------------------------------------------------------------------ #
    def load(self):
        self.entries.clear(); self._embeddings.clear(); self._by_scheme.clear()
        if self.path.exists():
            for line in self.path.read_text().splitlines():
                if not line.strip():
                    continue
                e = CodexEntry.model_validate_json(line)
                self._register(e, persist=False)

    def _register(self, entry: CodexEntry, persist: bool = True):
        self._by_scheme[entry.scheme_id] = len(self.entries)
        self.entries.append(entry)
        self._embeddings.append(np.array(entry.graph_signature, dtype=np.float32)
                                if entry.graph_signature else embed_scheme(entry.spec))
        if persist:
            with self.path.open("a") as f:
                f.write(entry.model_dump_json() + "\n")

    # ------------------------------------------------------------------ #
    def known_embeddings(self) -> list[np.ndarray]:
        return list(self._embeddings)

    def has(self, scheme_id: str) -> bool:
        return scheme_id in self._by_scheme

    def __len__(self):
        return len(self.entries)

    # ------------------------------------------------------------------ #
    def promote(self, spec: SchemeSpec, det: DetectionResult, fit: Fitness,
                generation: int) -> CodexEntry:
        emb = embed_scheme(spec)
        precedent, sim = self.kb.nearest(emb)
        no_precedent = sim < 0.30
        entry = CodexEntry(
            entry_id=f"#{len(self.entries) + 1}",
            scheme_id=spec.scheme_id,
            narrative=reporting.narrative(spec, det, fit),
            spec=spec,
            graph_signature=emb.tolist(),
            detection_rule=reporting.detection_rule(spec, det),
            closest_precedent="no known precedent" if no_precedent else
                              f"{precedent['title']} [{precedent.get('reference','')}]",
            precedent_distance=float(1.0 - sim),
            generation_discovered=generation,
            evasion_history=[det.evaded_both],
            fitness_trace=[fit.total],
            recall_now=0.0,
        )
        self._register(entry)
        return entry

    def update_recall(self, scheme_id: str, recall: float, evaded: bool, fitness: float):
        if scheme_id in self._by_scheme:
            e = self.entries[self._by_scheme[scheme_id]]
            e.recall_now = recall
            e.evasion_history.append(evaded)
            e.fitness_trace.append(fitness)
            self._rewrite()

    def _rewrite(self):
        with self.path.open("w") as f:
            for e in self.entries:
                f.write(e.model_dump_json() + "\n")

    # ------------------------------------------------------------------ #
    def summary(self) -> dict:
        no_prec = sum(1 for e in self.entries if e.closest_precedent == "no known precedent")
        fams: dict[str, int] = {}
        for e in self.entries:
            fams[e.spec.typology_family.value] = fams.get(e.spec.typology_family.value, 0) + 1
        return {
            "n_entries": len(self.entries),
            "n_no_precedent": no_prec,
            "by_family": fams,
            "avg_evasion_gens": float(np.mean([sum(e.evasion_history) for e in self.entries]))
                                 if self.entries else 0.0,
        }
