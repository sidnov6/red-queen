"""Orchestrator (Component 9) — the co-evolutionary generation loop.

A typed state machine (LangGraph-style: explicit phases, one shared state object,
event emission) that drives the Red Queen dynamic:

    GENERATE → COMPILE → INJECT → DETECT → ADJUDICATE → PROMOTE → LEARN
             → RE-TEST CODEX → HOLDOUT → METRICS → EVOLVE → (repeat)

It is the single place where all ten components meet. Every phase emits an event
so the dashboard can stream the loop live; full run state is persisted to JSON so
the UI can also reconstruct a finished run.
"""
from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable, Iterator

import numpy as np

from ..adversary.llm import build_adversary
from ..adversary.personas import default_population
from ..codex.codex import TypologyCodex
from ..compiler.compiler import SchemeCompiler
from ..config import Config, RUN_DIR
from ..data.synthetic import generate_background
from ..detector.detector import Detector
from ..data.features import FEATURE_DIM
from ..environment.environment import Environment
from ..evolution.controller import EvolutionController, ScoredScheme
from ..metrics.metrics import (
    GenerationMetrics, analyze_oscillation, coverage_score, time_to_detection,
)
from ..referee.referee import Referee
from ..rag.knowledge import KnowledgeBase
from ..schemas import CompiledScheme, SchemeSpec
from ..typology import embed_scheme


@dataclass
class SchemeRecord:
    scheme_id: str
    title: str
    family: str
    persona: str
    generation: int
    n_entities: int
    n_flows: int
    head_a: float
    head_b: float
    caught_by_a: bool
    caught_by_b: bool
    evaded_both: bool
    evasion: float
    novelty: float
    realism: float
    fitness: float
    reward_hack: bool
    promoted: bool
    parent_ids: list[str] = field(default_factory=list)
    tactics: list[str] = field(default_factory=list)


class RedQueenLoop:
    PHASES = ["generate", "compile", "inject", "detect", "adjudicate",
              "promote", "learn", "retest", "holdout", "metrics", "evolve"]

    def __init__(self, config: Config | None = None,
                 emit: Callable[[dict], None] | None = None,
                 run_id: str | None = None):
        self.cfg = config or Config()
        self.emit_cb = emit or (lambda e: None)
        self.run_id = run_id or f"run_{int(time.time())}"
        self.run_path = RUN_DIR / self.run_id
        self.run_path.mkdir(parents=True, exist_ok=True)

        self._build_components()
        self.generation = 0
        self.population: list[ScoredScheme] = []
        self.archive_embeddings: list[np.ndarray] = []
        self.history: list[GenerationMetrics] = []
        self.scheme_records: list[SchemeRecord] = []
        self._holdout = None
        self._holdout_data = None        # cached standardised Elliptic tensor (203k nodes)
        self._holdout_failed = False
        self._bootstrapped = False

    # ------------------------------------------------------------------ #
    def _build_components(self):
        c = self.cfg
        self.kb = KnowledgeBase(c.rag.embed_model)
        self.adversary = build_adversary(c.adversary, c.anthropic_api_key)
        self.personas = default_population(c.adversary.population_size)
        self.compiler = SchemeCompiler(max_timestep=30)
        self.referee = Referee(c.referee, self.kb)
        self.codex = TypologyCodex(self.kb, path=self.run_path / "codex.jsonl")
        self.evolution = EvolutionController(
            c.evolution, self.adversary, self.personas,
            retrieve=lambda fam: self.kb.family_examples(fam, c.adversary.rag_k),
            rng_seed=c.loop.seed,
        )
        self.background = generate_background(
            n_nodes=c.loop.background_nodes, max_timestep=30, seed=c.loop.seed)
        self.compiler.max_timestep = 30
        self.train_env = Environment(self.background, seed=c.loop.seed)
        self.detector = Detector(FEATURE_DIM, c.detector, device=c.device)

    def emit(self, etype: str, **payload):
        evt = {"run_id": self.run_id, "generation": self.generation,
               "type": etype, "ts": time.time(), **payload}
        self.emit_cb(evt)

    # ------------------------------------------------------------------ #
    #  Bootstrap — seed the detector with an initial set of "known" typologies
    # ------------------------------------------------------------------ #
    def bootstrap(self):
        self.emit("phase", phase="bootstrap", message="Seeding detector with known typologies")
        # The detector only "knows" a subset of families at bootstrap (historical
        # knowledge). The remaining families are genuinely novel to it, so the
        # adversary can evade early — this lag is the seed of the Red Queen oscillation.
        known = self.personas[: max(1, self.cfg.loop.bootstrap_families)]
        seeds: list[SchemeSpec] = []
        for p in known:
            rag = self.kb.family_examples(p.family.value, self.cfg.adversary.rag_k)
            for soph in (0.25, 0.45):     # a couple of variants per known family
                seeds.append(self.adversary.generate(p, rag, generation=0, sophistication=soph))
        compiled = self._compile_unique(seeds)
        for c in compiled:
            self.train_env.inject(c)
            self.archive_embeddings.append(embed_scheme(c.spec))
        self.detector.fit_standardizer(self.train_env.graph)
        log = self.detector.bootstrap(self.train_env.graph)

        # Also bootstrap Head A on the REAL Elliptic train split so the frozen
        # test holdout is a meaningful anti-overfit anchor (§4, §8). Cached as a
        # tensor so we don't recompute 203k features every generation.
        real_auc = None
        if self.cfg.loop.elliptic_bootstrap:
            self._ensure_holdout()
            if self._holdout_data is not None:
                self.emit("phase", phase="bootstrap", message="Bootstrapping detector on real Elliptic")
                self.detector.train_supervised_on_data(self._holdout_data,
                                                       self.cfg.loop.elliptic_bootstrap_epochs)
                ev = self._eval_holdout(0, force=True)
                real_auc = ev.get("pr_auc")

        self._bootstrapped = True
        self.detector.save(self.run_path / "detector_boot.pt")
        self.emit("bootstrap_done",
                  head_a_loss=round(log["head_a_loss"][-1], 4),
                  head_b_loss=round(log["head_b_loss"][-1], 5),
                  n_seed_schemes=len(compiled),
                  holdout_pr_auc=real_auc,
                  background=self.background.stats(),
                  embed_mode=self.kb.embed_mode)
        return self

    def _compile_unique(self, specs: list[SchemeSpec]) -> list[CompiledScheme]:
        out, seen = [], set()
        for s in specs:
            if s.scheme_id in seen:
                continue
            seen.add(s.scheme_id)
            out.append(self.compiler.compile(s))
        return out

    # ------------------------------------------------------------------ #
    #  One generation
    # ------------------------------------------------------------------ #
    def run_generation(self) -> GenerationMetrics:
        if not self._bootstrapped:
            self.bootstrap()
        self.generation += 1
        g = self.generation
        t0 = time.time()

        # --- GENERATE -------------------------------------------------- #
        self.emit("phase", phase="generate")
        if not self.population:
            specs = [self.adversary.generate(
                        p, self.kb.family_examples(p.family.value, self.cfg.adversary.rag_k),
                        g, sophistication=0.35) for p in self.personas]
        else:
            specs = self.evolution.next_generation(self.population, g,
                                                   self.cfg.loop.schemes_per_generation)
        self.emit("generated", n=len(specs))

        # --- COMPILE + INJECT (fresh test environment) ----------------- #
        self.emit("phase", phase="compile")
        compiled = self._compile_unique(specs)
        test_env = Environment(self.background, seed=self.cfg.loop.seed + g).reset()
        self.emit("phase", phase="inject")
        for c in compiled:
            test_env.inject(c)

        # --- DETECT (on schemes the detector has NOT trained on) ------- #
        self.emit("phase", phase="detect")
        detections = self.detector.score_schemes(test_env)

        # --- ADJUDICATE + PROMOTE -------------------------------------- #
        self.emit("phase", phase="adjudicate")
        scored: list[ScoredScheme] = []
        records: list[SchemeRecord] = []
        gen_embeddings: list[np.ndarray] = []
        n_promoted = 0
        for c in compiled:
            spec = c.spec
            det = detections[spec.scheme_id]
            emb = embed_scheme(spec)
            # novelty = distance from the nearest existing CODEX entry (§5), plus
            # this generation's schemes so near-duplicates don't all promote at once
            known = self.codex.known_embeddings() + gen_embeddings
            fit = self.referee.adjudicate(spec, det, known)
            gen_embeddings.append(emb)

            promoted = False
            if self.referee.should_promote(fit) and not self.codex.has(spec.scheme_id):
                self.codex.promote(spec, det, fit, g)
                promoted = True
                n_promoted += 1
                self.emit("promoted", scheme_id=spec.scheme_id, title=spec.title,
                          family=spec.typology_family.value,
                          entry_id=self.codex.entries[-1].entry_id,
                          no_precedent=self.codex.entries[-1].closest_precedent == "no known precedent")

            scored.append(ScoredScheme(spec=spec, fitness=fit, embedding=emb))
            records.append(SchemeRecord(
                scheme_id=spec.scheme_id, title=spec.title,
                family=spec.typology_family.value, persona=spec.persona, generation=g,
                n_entities=spec.n_entities, n_flows=spec.n_flows,
                head_a=round(det.head_a_score, 4), head_b=round(det.head_b_score, 4),
                caught_by_a=det.caught_by_a, caught_by_b=det.caught_by_b,
                evaded_both=det.evaded_both, evasion=fit.evasion, novelty=round(fit.novelty, 4),
                realism=round(fit.realism, 4), fitness=round(fit.total, 4),
                reward_hack=fit.is_reward_hack, promoted=promoted,
                parent_ids=spec.parent_ids,
                tactics=[t.value for t in spec.obfuscation_tactics],
            ))
        self.archive_embeddings.extend(gen_embeddings)
        self.scheme_records.extend(records)

        # --- LEARN: add this gen's schemes to the cumulative pool, fine-tune
        self.emit("phase", phase="learn")
        for c in compiled:
            self.train_env.inject(c)
        ft = self.detector.finetune(self.train_env.graph)
        # light replay on the real Elliptic train split so fine-tuning on synthetic
        # schemes doesn't catastrophically forget the real-world signal (keeps the
        # holdout anchor honest — it should hold, not degrade)
        if self._holdout_data is not None and self.cfg.loop.elliptic_replay_epochs > 0:
            self.detector.train_supervised_on_data(self._holdout_data,
                                                   self.cfg.loop.elliptic_replay_epochs)

        # --- RE-TEST CODEX (time-to-detection signal) ------------------ #
        self.emit("phase", phase="retest")
        self._retest_codex(g)

        # --- HOLDOUT (anti-overfit anchor) ----------------------------- #
        self.emit("phase", phase="holdout")
        holdout = self._eval_holdout(g)

        # --- METRICS --------------------------------------------------- #
        self.emit("phase", phase="metrics")
        m = self._compute_metrics(g, records, scored, n_promoted, holdout, t0)
        self.history.append(m)

        # --- EVOLVE (set up next gen's parents) ------------------------ #
        self.population = scored
        self._persist()
        self.emit("generation_done", metrics=m.to_dict(),
                  oscillation=self.oscillation().verdict)
        return m

    # ------------------------------------------------------------------ #
    def _retest_codex(self, g: int):
        if len(self.codex) == 0:
            return
        env = Environment(self.background, seed=self.cfg.loop.seed + 9999 + g).reset()
        id_to_nodes = {}
        for e in self.codex.entries:
            c = self.compiler.compile(e.spec)
            env.inject(c)
            id_to_nodes[e.scheme_id] = c
        dets = self.detector.score_schemes(env)
        for e in self.codex.entries:
            det = dets.get(e.scheme_id)
            if det is None:
                continue
            nodes = env.scheme_index.get(e.scheme_id, [])
            recall = float(np.mean([det.node_scores.get(n, 0.0) >= self.cfg.detector.head_a_threshold
                                    for n in nodes])) if nodes else 0.0
            self.codex.update_recall(e.scheme_id, round(recall, 4), det.evaded_both,
                                     fitness=float(recall))

    def _ensure_holdout(self):
        """Load the real Elliptic graph once and cache its standardised tensor."""
        if self._holdout is not None or self._holdout_failed:
            return
        try:
            from ..data.elliptic import load_elliptic, holdout_truth
            self.emit("phase", phase="holdout", message="Loading real Elliptic (first time)")
            self._holdout = load_elliptic()
            if self._holdout.get("full_labels") is None:
                self._holdout["full_labels"] = holdout_truth()["full_labels"]
            self._holdout_data = self.detector.prepare_data(self._holdout["graph"])
        except Exception as ex:   # download/parse failure → degrade gracefully
            self._holdout_failed = True
            self.emit("holdout_unavailable", error=str(ex)[:200])

    def _eval_holdout(self, g: int, force: bool = False) -> dict:
        nan = {"pr_auc": float("nan"), "roc_auc": float("nan")}
        if not force and (g % self.cfg.loop.holdout_eval_every != 0):
            return nan
        self._ensure_holdout()
        if self._holdout_data is None:
            return nan
        try:
            return self.detector.evaluate_holdout_data(
                self._holdout_data, self._holdout["test_mask"], self._holdout["full_labels"])
        except Exception as ex:
            self.emit("holdout_unavailable", error=str(ex)[:200])
            return nan

    def _compute_metrics(self, g, records, scored, n_promoted, holdout, t0) -> GenerationMetrics:
        n = len(records)
        ev = np.array([r.evaded_both for r in records], dtype=float)
        pressure = np.array([s.fitness.evasion for s in scored], dtype=float)
        partial = np.array([(r.caught_by_a ^ r.caught_by_b) for r in records], dtype=float)
        return GenerationMetrics(
            generation=g, n_schemes=n,
            evasion_rate=float(ev.mean()) if n else 0.0,
            evasion_pressure=float(pressure.mean()) if len(pressure) else 0.0,
            partial_evasion_rate=float(partial.mean()) if n else 0.0,
            catch_rate=float(1.0 - ev.mean()) if n else 0.0,
            mean_head_a=float(np.mean([r.head_a for r in records])) if n else 0.0,
            mean_head_b=float(np.mean([r.head_b for r in records])) if n else 0.0,
            mean_fitness=float(np.mean([s.fitness.total for s in scored])) if scored else 0.0,
            mean_novelty=float(np.mean([s.fitness.novelty for s in scored])) if scored else 0.0,
            mean_realism=float(np.mean([s.fitness.realism for s in scored])) if scored else 0.0,
            reward_hack_rate=float(np.mean([r.reward_hack for r in records])) if n else 0.0,
            n_promoted=n_promoted, codex_size=len(self.codex),
            holdout_pr_auc=holdout.get("pr_auc", float("nan")),
            holdout_roc_auc=holdout.get("roc_auc", float("nan")),
            coverage=coverage_score([s.embedding for s in scored]),
            mean_time_to_detection=time_to_detection(self.codex.entries),
        )

    # ------------------------------------------------------------------ #
    def oscillation(self):
        # the Red Queen signal is the multi-objective evasion pressure (partial
        # credit), not just the rarer both-heads "gold" rate
        return analyze_oscillation([m.evasion_pressure for m in self.history])

    def run(self, generations: int | None = None) -> Iterator[GenerationMetrics]:
        n = generations or self.cfg.loop.generations
        if not self._bootstrapped:
            self.bootstrap()
        for _ in range(n):
            yield self.run_generation()

    # ------------------------------------------------------------------ #
    def _persist(self):
        state = {
            "run_id": self.run_id,
            "generation": self.generation,
            "config": self.cfg.to_dict(),
            "embed_mode": self.kb.embed_mode,
            "adversary_backend": self.adversary.name,
            "history": [m.to_dict() for m in self.history],
            "oscillation": asdict(self.oscillation()),
            "codex_summary": self.codex.summary(),
            "scheme_records": [asdict(r) for r in self.scheme_records[-400:]],
            "background": self.background.stats(),
        }
        (self.run_path / "state.json").write_text(json.dumps(state, indent=2, default=float))

    def snapshot(self) -> dict:
        return {
            "run_id": self.run_id,
            "generation": self.generation,
            "history": [m.to_dict() for m in self.history],
            "oscillation": asdict(self.oscillation()),
            "codex_summary": self.codex.summary(),
            "adversary_backend": self.adversary.name,
            "embed_mode": self.kb.embed_mode,
        }
