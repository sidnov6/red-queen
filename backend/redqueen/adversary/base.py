"""Adversary generator interface.

Two interchangeable backends implement this: a deterministic procedural engine
(`mock`) and an Anthropic-backed engine (`llm`). The orchestrator only ever talks
to this interface, so swapping creativity from free/offline to frontier-model is a
one-line config change. Every backend MUST return a Pydantic-validated SchemeSpec.
"""
from __future__ import annotations

import abc

from .personas import Persona
from ..schemas import SchemeSpec


class AdversaryBackend(abc.ABC):
    name: str = "base"

    @abc.abstractmethod
    def generate(self, persona: Persona, rag_context: list[dict], generation: int,
                 sophistication: float = 0.3) -> SchemeSpec:
        ...

    @abc.abstractmethod
    def mutate(self, spec: SchemeSpec, rag_context: list[dict], generation: int) -> SchemeSpec:
        ...

    @abc.abstractmethod
    def crossover(self, a: SchemeSpec, b: SchemeSpec, generation: int) -> SchemeSpec:
        ...
