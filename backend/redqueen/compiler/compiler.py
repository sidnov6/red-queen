"""Scheme Compiler (Component 2).

Deterministic translator: a validated SchemeSpec → a concrete subgraph of
synthetic transactions. This is the bridge that keeps the LLM creative while
making its output ML-trainable. The compiler expands each Flow template into
concrete edges according to its amount/timing pattern and obfuscation tactics,
assigns each entity a node, and declares "anchor" points where the subgraph
should be stitched into the legitimate background (so it isn't a tell-tale
floating island).

Compilation is seeded by the scheme_id so the same spec always yields the same
subgraph — reproducibility is a hard requirement for the metrics to mean anything.
"""
from __future__ import annotations

import hashlib

import numpy as np

from ..schemas import (
    AmountPattern, CompiledScheme, CompiledTransaction, Flow, ObfuscationTactic,
    SchemeSpec, TimingPattern,
)

STRUCTURING_THRESHOLD = 10_000.0


def _seed_from(scheme_id: str) -> int:
    return int(hashlib.sha1(scheme_id.encode()).hexdigest()[:8], 16)


def _expand_amounts(flow: Flow, rng: np.random.Generator) -> np.ndarray:
    n = flow.repetitions
    base = flow.base_amount
    p = flow.amount_pattern
    if p == AmountPattern.FIXED:
        return np.full(n, base)
    if p == AmountPattern.STRUCTURED:
        # deliberately just under the reporting threshold
        ceil = min(base, STRUCTURING_THRESHOLD * 0.99)
        return np.clip(ceil - rng.uniform(0, STRUCTURING_THRESHOLD * 0.08, n), 1, ceil)
    if p == AmountPattern.FAN_DECAY:
        return base * np.linspace(1.0, 0.3, n) * rng.uniform(0.9, 1.1, n)
    if p == AmountPattern.ROUND_TRIP:
        return np.full(n, base) * rng.uniform(0.98, 1.02, n)
    if p == AmountPattern.RANDOMIZED:
        return np.maximum(1.0, base * rng.lognormal(0.0, 0.5, n))
    if p == AmountPattern.ESCALATING:
        return base * np.linspace(0.5, 2.0, n) * rng.uniform(0.95, 1.05, n)
    return np.full(n, base)


def _expand_timesteps(flow: Flow, start_ts: int, span: int,
                      rng: np.random.Generator) -> np.ndarray:
    n = flow.repetitions
    t = flow.timing
    if t == TimingPattern.BURST:
        return start_ts + rng.integers(0, 2, n)
    if t == TimingPattern.DRIP:
        return start_ts + np.sort(rng.integers(0, max(span, 1), n))
    if t == TimingPattern.PERIODIC:
        step = max(1, span // max(n, 1))
        return start_ts + (np.arange(n) * step) % max(span, 1)
    if t == TimingPattern.RANDOM_JITTER:
        return start_ts + rng.integers(0, max(span, 1), n)
    if t == TimingPattern.NIGHT_OWL:
        return start_ts + rng.choice([0, 1, span - 1 if span > 1 else 0], n)
    return start_ts + rng.integers(0, max(span, 1), n)


class SchemeCompiler:
    def __init__(self, max_timestep: int = 30):
        self.max_timestep = max_timestep

    def compile(self, spec: SchemeSpec) -> CompiledScheme:
        rng = np.random.default_rng(_seed_from(spec.scheme_id))
        ent_index = {e.id: i for i, e in enumerate(spec.entities)}
        k = len(spec.entities)

        # scheme lives in a temporal window inside the environment's range
        span = max(2, self.max_timestep // 3)
        start_ts = int(rng.integers(1, max(2, self.max_timestep - span)))

        # per-entity timestep = earliest activity (refined as edges are added)
        node_ts = np.full(k, start_ts, dtype=np.int64)

        txns: list[CompiledTransaction] = []
        local_edges: list[tuple[int, int]] = []
        txn_counter = 0

        tactics = set(spec.obfuscation_tactics)

        for flow in spec.flows:
            si, di = ent_index[flow.src], ent_index[flow.dst]
            amounts = _expand_amounts(flow, rng)
            tss = _expand_timesteps(flow, start_ts, span, rng).clip(1, self.max_timestep)

            # tactic-driven fragmentation: split each payment into smaller pieces
            if ObfuscationTactic.AMOUNT_FRAGMENTATION in tactics and flow.repetitions <= 50:
                amounts = amounts / 2.0
                amounts = np.repeat(amounts, 2)
                tss = np.repeat(tss, 2)

            for amt, ts in zip(amounts, tss):
                txns.append(CompiledTransaction(
                    txn_id=f"{spec.scheme_id}_t{txn_counter}",
                    src_node=si, dst_node=di,         # LOCAL indices; env offsets later
                    amount=float(amt), timestep=int(ts),
                    scheme_id=spec.scheme_id, is_illicit=True,
                ))
                local_edges.append((si, di))
                node_ts[si] = min(node_ts[si], int(ts))
                node_ts[di] = min(node_ts[di], int(ts))
                txn_counter += 1

        # circular flow / round-tripping: close the loop back to the origin
        if {ObfuscationTactic.CIRCULAR_FLOW, ObfuscationTactic.ROUND_TRIPPING} & tactics and k >= 3:
            txns.append(CompiledTransaction(
                txn_id=f"{spec.scheme_id}_loop",
                src_node=k - 1, dst_node=0,
                amount=float(spec.flows[0].base_amount * rng.uniform(0.8, 1.0)),
                timestep=int(min(self.max_timestep, start_ts + span)),
                scheme_id=spec.scheme_id, is_illicit=True,
            ))
            local_edges.append((k - 1, 0))

        compiled = CompiledScheme(
            scheme_id=spec.scheme_id,
            spec=spec,
            node_ids=list(range(k)),       # local; env reassigns to global indices
            transactions=txns,
        )
        # store node timesteps + anchor hints on the object for the environment
        compiled.feature_vectors = {}      # features are computed graph-wide downstream
        compiled.__dict__["_node_timesteps"] = node_ts
        compiled.__dict__["_anchors"] = self._anchor_points(spec, ent_index, rng)
        return compiled

    @staticmethod
    def _anchor_points(spec: SchemeSpec, ent_index: dict, rng) -> list[tuple[int, str]]:
        """Which local entities link out to the legit background, and direction.

        Placement / smurfing schemes need cash-in points; layering needs an exit.
        These stitches are what let an injected subgraph blend into normal traffic.
        """
        anchors: list[tuple[int, str]] = []
        # sources (no controlled inflow) get an inbound anchor from the economy
        controlled = {e.id for e in spec.entities if e.is_controlled}
        for e in spec.entities:
            if not e.is_controlled:
                # an unwitting counterparty bridges to the real economy
                anchors.append((ent_index[e.id], "both"))
        # always provide at least one in and one out anchor
        if not anchors:
            anchors.append((0, "in"))
            anchors.append((len(spec.entities) - 1, "out"))
        return anchors
