"""Evolution Controller (Component 6).

Drives the population from one generation to the next under multi-objective
pressure. Selection is tournament on total fitness, but with explicit
diversity-preservation so the population doesn't collapse onto a single exploit
(§13 mode-collapse mitigation):

  • elites            — top schemes by fitness carried forward as parents;
  • novelty slots     — most-novel schemes seeded into the next gen regardless of
                        total fitness (novelty search);
  • random immigrants — fresh persona generations injected each generation;
  • mutation/crossover— the rest, via the adversary backend.

The controller is backend-agnostic: it asks the adversary interface to mutate /
cross / generate, so mock and LLM behave identically here.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..adversary.base import AdversaryBackend
from ..adversary.personas import Persona
from ..config import EvolutionConfig
from ..schemas import Fitness, SchemeSpec


@dataclass
class ScoredScheme:
    spec: SchemeSpec
    fitness: Fitness
    embedding: np.ndarray


class EvolutionController:
    def __init__(self, cfg: EvolutionConfig, adversary: AdversaryBackend,
                 personas: list[Persona], retrieve, rng_seed: int = 1337):
        self.cfg = cfg
        self.adversary = adversary
        self.personas = personas
        self.retrieve = retrieve            # callable(family_value) -> list[dict] rag context
        self.rng = np.random.default_rng(rng_seed)

    # ------------------------------------------------------------------ #
    def _tournament(self, pop: list[ScoredScheme]) -> ScoredScheme:
        k = min(self.cfg.tournament_size, len(pop))
        contenders = self.rng.choice(len(pop), size=k, replace=False)
        best = max((pop[int(i)] for i in contenders), key=lambda s: s.fitness.total)
        return best

    def _rag(self, persona: Persona) -> list[dict]:
        try:
            return self.retrieve(persona.family.value)
        except Exception:
            return []

    def _persona_for(self, spec: SchemeSpec) -> Persona:
        for p in self.personas:
            if p.family == spec.typology_family:
                return p
        return self.personas[0]

    # ------------------------------------------------------------------ #
    def next_generation(self, pop: list[ScoredScheme], generation: int,
                        target_size: int) -> list[SchemeSpec]:
        if not pop:
            # gen 0 already handled elsewhere; produce fresh immigrants
            return [self.adversary.generate(p, self._rag(p), generation, 0.3)
                    for p in self.personas[:target_size]]

        by_fitness = sorted(pop, key=lambda s: s.fitness.total, reverse=True)
        by_novelty = sorted(pop, key=lambda s: s.fitness.novelty, reverse=True)

        children: list[SchemeSpec] = []
        seen_hashes: set[str] = set()

        def add(spec: SchemeSpec):
            if spec.scheme_id not in seen_hashes:
                seen_hashes.add(spec.scheme_id)
                children.append(spec)

        # 1) novelty-preservation slots: mutate the most novel to explore around them
        for s in by_novelty[: self.cfg.novelty_slots]:
            persona = self._persona_for(s.spec)
            add(self.adversary.mutate(s.spec, self._rag(persona), generation))

        # 2) random immigrants: fresh blood against collapse
        for _ in range(self.cfg.random_immigrants):
            persona = self.personas[int(self.rng.integers(0, len(self.personas)))]
            soph = float(self.rng.uniform(0.25, 0.55))
            add(self.adversary.generate(persona, self._rag(persona), generation, soph))

        # 3) elitism: carry the single best spec unchanged (it survives to be re-tested)
        add(by_fitness[0].spec)

        # 4) fill the rest with tournament-selected mutation / crossover
        guard = 0
        while len(children) < target_size and guard < target_size * 8:
            guard += 1
            r = self.rng.random()
            if r < self.cfg.crossover_rate and len(pop) >= 2:
                a, b = self._tournament(pop), self._tournament(pop)
                add(self.adversary.crossover(a.spec, b.spec, generation))
            elif r < self.cfg.crossover_rate + self.cfg.mutation_rate:
                parent = self._tournament(pop)
                persona = self._persona_for(parent.spec)
                add(self.adversary.mutate(parent.spec, self._rag(persona), generation))
            else:
                persona = self.personas[int(self.rng.integers(0, len(self.personas)))]
                add(self.adversary.generate(persona, self._rag(persona), generation,
                                            float(self.rng.uniform(0.3, 0.7))))

        return children[:target_size]
