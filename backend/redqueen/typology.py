"""Shared typology-embedding utilities.

A scheme's *typology embedding* is the vector used for both novelty search
(distance from known schemes) and realism (distance to the real corpus). We embed
a canonical textual rendering of the scheme's structure so semantically similar
schemes land near each other regardless of entity-id noise.
"""
from __future__ import annotations

import numpy as np

from .schemas import SchemeSpec
from .rag.embeddings import get_embedder


def _structural_descriptors(spec: SchemeSpec) -> str:
    """Quantised structural fingerprint so genuinely different topologies embed
    apart (otherwise all same-family schemes collapse to one point and novelty
    search has nothing to chase)."""
    deg: dict[str, int] = {}
    for f in spec.flows:
        deg[f.src] = deg.get(f.src, 0) + 1
        deg[f.dst] = deg.get(f.dst, 0) + 1
    max_deg = max(deg.values()) if deg else 0
    avg_deg = (sum(deg.values()) / len(deg)) if deg else 0.0
    topo = "hub" if max_deg >= 8 else ("relayed" if max_deg >= 4 else "chain")
    size = "small" if spec.n_entities < 6 else ("medium" if spec.n_entities < 15 else "large")
    reps = sorted({f.repetitions for f in spec.flows})
    return (f"topology={topo} max_degree={max_deg} avg_degree={avg_deg:.1f} "
            f"size={size} chain_depth≈{spec.n_flows} repetitions={reps}")


def scheme_text(spec: SchemeSpec) -> str:
    """Canonical structural rendering of a scheme for embedding."""
    ent_types = sorted({e.type.value for e in spec.entities})
    juris = sorted({e.jurisdiction for e in spec.entities})
    amt = sorted({f.amount_pattern.value for f in spec.flows})
    tim = sorted({f.timing.value for f in spec.flows})
    tactics = sorted(t.value for t in spec.obfuscation_tactics)
    return (
        f"family={spec.typology_family.value}; "
        f"entities={spec.n_entities} types={ent_types}; "
        f"jurisdictions={juris}; flows={spec.n_flows}; "
        f"amount_patterns={amt}; timing={tim}; "
        f"tactics={tactics}; {_structural_descriptors(spec)}. {spec.rationale}"
    )


def embed_scheme(spec: SchemeSpec) -> np.ndarray:
    return get_embedder().encode(scheme_text(spec))
