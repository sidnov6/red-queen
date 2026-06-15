"""Anthropic-backed adversary (frontier-model creative engine).

Implements the same contract as the mock backend. It forces the model to emit a
schema-valid SchemeSpec via tool use (so the Compiler can consume it directly),
validates with Pydantic, retries once on failure, and falls back to the mock
engine if the API is unavailable — the loop never stalls on a network error.

Prompts stay at the pattern level (§14): the tool schema only admits structural
fields, never operational prose.
"""
from __future__ import annotations

import json

from .base import AdversaryBackend
from .mock import MockAdversary
from .personas import Persona
from ..schemas import SchemeSpec


def _spec_tool_schema() -> dict:
    """JSON schema for the tool the model must call (derived from SchemeSpec)."""
    schema = SchemeSpec.model_json_schema()
    # Anthropic tool input_schema must be a plain object schema
    schema.pop("$defs", None)  # inlined below by pydantic ref-resolution at runtime
    return SchemeSpec.model_json_schema()


class LLMAdversary(AdversaryBackend):
    name = "anthropic"

    def __init__(self, api_key: str, model: str = "claude-opus-4-8", temperature: float = 1.0,
                 base_seed: int = 1337):
        self.model = model
        self.temperature = temperature
        self._fallback = MockAdversary(base_seed)
        self._client = None
        try:
            import anthropic

            self._client = anthropic.Anthropic(api_key=api_key)
        except Exception:
            self._client = None
        self._tool = {
            "name": "emit_scheme_spec",
            "description": "Emit a structural, schema-valid laundering scheme specification "
                           "for the defensive detection sandbox. Pattern-level only.",
            "input_schema": SchemeSpec.model_json_schema(),
        }

    # ------------------------------------------------------------------ #
    def _call(self, system: str, user: str) -> SchemeSpec | None:
        if self._client is None:
            return None
        for _ in range(2):
            try:
                msg = self._client.messages.create(
                    model=self.model,
                    max_tokens=2048,
                    temperature=self.temperature,
                    system=system,
                    tools=[self._tool],
                    tool_choice={"type": "tool", "name": "emit_scheme_spec"},
                    messages=[{"role": "user", "content": user}],
                )
                for block in msg.content:
                    if getattr(block, "type", None) == "tool_use":
                        return SchemeSpec.model_validate(block.input)
            except Exception:
                continue
        return None

    @staticmethod
    def _context(rag_context: list[dict]) -> str:
        lines = [f"- {c['title']} [{c.get('reference','')}]: {c['text']}" for c in rag_context]
        return "Retrieved real typologies to ground your scheme:\n" + "\n".join(lines)

    # ------------------------------------------------------------------ #
    def generate(self, persona: Persona, rag_context: list[dict], generation: int,
                 sophistication: float = 0.3) -> SchemeSpec:
        user = (
            f"{self._context(rag_context)}\n\n"
            f"Invent ONE structurally novel {persona.family.value} scheme (generation "
            f"{generation}, target sophistication {sophistication:.2f}). Favour these "
            f"tactics where natural: {[t.value for t in persona.favoured_tactics]}. "
            "Return only the tool call."
        )
        spec = self._call(persona.system_prompt, user)
        if spec is None:
            spec = self._fallback.generate(persona, rag_context, generation, sophistication)
        spec.generation = generation
        spec.persona = persona.name
        return spec

    def mutate(self, spec: SchemeSpec, rag_context: list[dict], generation: int) -> SchemeSpec:
        user = (
            f"{self._context(rag_context)}\n\nHere is an existing scheme as JSON:\n"
            f"{json.dumps(spec.model_dump(mode='json'), indent=2)}\n\n"
            "Rewrite it to be HARDER for a graph detector to flag while staying realistic "
            "(deepen layering, fragment amounts, add plausible obfuscation). Return the tool call."
        )
        persona = _persona_for(spec.typology_family)
        out = self._call(persona.system_prompt, user)
        if out is None:
            return self._fallback.mutate(spec, rag_context, generation)
        out.parent_ids = [spec.scheme_id]
        out.generation = generation
        out.persona = spec.persona
        return out

    def crossover(self, a: SchemeSpec, b: SchemeSpec, generation: int) -> SchemeSpec:
        user = (
            "Merge the obfuscation tactics and topology of these two parent schemes into "
            "one coherent, realistic hybrid:\n\nPARENT A:\n"
            f"{json.dumps(a.model_dump(mode='json'), indent=2)}\n\nPARENT B:\n"
            f"{json.dumps(b.model_dump(mode='json'), indent=2)}\n\nReturn the tool call."
        )
        persona = _persona_for(a.typology_family)
        out = self._call(persona.system_prompt, user)
        if out is None:
            return self._fallback.crossover(a, b, generation)
        out.parent_ids = [a.scheme_id, b.scheme_id]
        out.generation = generation
        return out


def _persona_for(family):
    from .personas import PERSONAS
    for p in PERSONAS:
        if p.family == family:
            return p
    return PERSONAS[0]


def build_adversary(cfg, api_key: str = "") -> AdversaryBackend:
    """Factory: pick the backend from config, gracefully degrade to mock."""
    if cfg.backend == "anthropic" and api_key:
        return LLMAdversary(api_key, cfg.model, cfg.temperature, cfg.seed)
    return MockAdversary(cfg.seed)
