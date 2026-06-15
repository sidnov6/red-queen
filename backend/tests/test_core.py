"""Core invariants of the RED QUEEN pipeline.

Run with:  python -m pytest tests/ -q   (from backend/)
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from redqueen.schemas import (
    AmountPattern, Entity, EntityType, Flow, ObfuscationTactic, SchemeSpec,
    TimingPattern, TypologyFamily,
)
from redqueen.compiler.compiler import SchemeCompiler
from redqueen.data.features import FEATURE_DIM, compute_node_features
from redqueen.data.synthetic import generate_background
from redqueen.environment.environment import Environment
from redqueen.adversary.mock import MockAdversary
from redqueen.adversary.personas import PERSONAS


def _spec() -> SchemeSpec:
    return SchemeSpec(
        typology_family=TypologyFamily.SMURFING,
        title="test fan",
        entities=[Entity(id="a", type=EntityType.INDIVIDUAL)]
        + [Entity(id=f"m{i}", type=EntityType.MULE_ACCOUNT) for i in range(4)],
        flows=[Flow(src="a", dst=f"m{i}", amount_pattern=AmountPattern.STRUCTURED,
                    timing=TimingPattern.BURST, base_amount=9000, repetitions=2)
               for i in range(4)],
        obfuscation_tactics=[ObfuscationTactic.STRUCTURING],
        rationale="grounded in FATF structuring",
    )


def test_schema_rejects_dangling_flow():
    with pytest.raises(Exception):
        SchemeSpec(
            typology_family=TypologyFamily.SMURFING, title="bad",
            entities=[Entity(id="a", type=EntityType.INDIVIDUAL),
                      Entity(id="b", type=EntityType.INDIVIDUAL)],
            flows=[Flow(src="a", dst="ghost", amount_pattern=AmountPattern.FIXED,
                        timing=TimingPattern.BURST)],
            obfuscation_tactics=[ObfuscationTactic.LAYERING], rationale="x" * 10,
        )


def test_scheme_id_is_content_hash_and_stable():
    s1, s2 = _spec(), _spec()
    assert s1.scheme_id.startswith("sch_")
    assert s1.scheme_id == s2.scheme_id  # deterministic from content


def test_compiler_is_deterministic():
    spec = _spec()
    c1 = SchemeCompiler(max_timestep=30).compile(spec)
    c2 = SchemeCompiler(max_timestep=30).compile(spec)
    assert c1.n_txns == c2.n_txns and c1.n_txns > 0
    assert [t.amount for t in c1.transactions] == [t.amount for t in c2.transactions]


def test_feature_dim_and_no_nan():
    edges = np.array([[0, 1], [1, 2], [2, 0]], dtype=np.int64)
    feats = compute_node_features(3, edges, np.ones(3, dtype=np.int64),
                                  amounts=np.array([1.0, 2.0, 3.0]))
    assert feats.shape == (3, FEATURE_DIM)
    assert not np.isnan(feats).any()


def test_injection_adds_illicit_nodes():
    bg = generate_background(n_nodes=300, max_timestep=10, seed=3)
    env = Environment(bg, seed=3)
    before = env.graph.illicit_mask.sum()
    comp = SchemeCompiler(max_timestep=10).compile(_spec())
    env.inject(comp)
    after = env.graph.illicit_mask.sum()
    assert after - before == comp.n_nodes
    assert comp.scheme_id in env.scheme_index


def test_mutation_raises_sophistication():
    mock = MockAdversary()
    persona = PERSONAS[3]  # smurfing
    base = mock.generate(persona, [], generation=1, sophistication=0.3)
    mut = mock.mutate(base, [], generation=2)
    assert mut.parent_ids == [base.scheme_id]
    # mutated scheme should be more blended (lower max degree) or carry more tactics
    assert len(mut.obfuscation_tactics) >= len(base.obfuscation_tactics)
