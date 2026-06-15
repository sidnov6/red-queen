"""Explainability & Reporting (Component 10).

Turns a scheme + its detection evidence into a regulator-readable narrative and a
plain-language detection rule. Template-based by default (deterministic, offline);
an Anthropic backend can produce richer prose for the same inputs. Stays at the
typology/pattern level (§14) — describes structure and signature, never an
operational playbook.
"""
from __future__ import annotations

from collections import Counter

from ..schemas import DetectionResult, Fitness, SchemeSpec

_FAMILY_PROSE = {
    "trade_based": "value is shifted under cover of cross-border trade",
    "shell_layering": "funds are passed through a chain of shell entities to break the audit trail",
    "crypto_mixing": "virtual assets are pooled and peeled to sever the source-destination link",
    "smurfing": "amounts are split below reporting thresholds and reconsolidated",
    "wash_trading": "controlled accounts trade with one another to fabricate activity",
    "mule_network": "proceeds fan out across recruited accounts and reconsolidate",
}


def _topology_summary(spec: SchemeSpec) -> str:
    types = Counter(e.type.value for e in spec.entities)
    type_str = ", ".join(f"{n}× {t}" for t, n in types.most_common())
    juris = sorted({e.jurisdiction for e in spec.entities})
    return (f"{spec.n_entities} entities ({type_str}) across jurisdictions {juris}, "
            f"linked by {spec.n_flows} fund-flow templates")


def narrative(spec: SchemeSpec, det: DetectionResult | None = None,
              fit: Fitness | None = None) -> str:
    base = _FAMILY_PROSE.get(spec.typology_family.value, "illicit value is moved and obscured")
    tactics = ", ".join(t.value.replace("_", " ") for t in spec.obfuscation_tactics)
    s = (f"This is a {spec.typology_family.value.replace('_',' ')} typology in which {base}. "
         f"Structurally it comprises {_topology_summary(spec)}. "
         f"Obfuscation is achieved through {tactics}. {spec.rationale}")
    if fit is not None:
        s += (f" The referee scored realism {fit.realism:.2f}, novelty {fit.novelty:.2f} "
              f"and evasion {fit.evasion:.2f}.")
    if det is not None:
        if det.evaded_both:
            s += " On first contact it evaded both the supervised and the anomaly head."
        elif det.caught:
            heads = []
            if det.caught_by_a:
                heads.append("supervised classifier")
            if det.caught_by_b:
                heads.append("anomaly autoencoder")
            s += f" It was flagged by the {' and '.join(heads)}."
    return s


def detection_rule(spec: SchemeSpec, det: DetectionResult | None = None) -> str:
    """Plain-language description of the signature the detector keys on."""
    cues = []
    fam = spec.typology_family.value
    if fam == "smurfing":
        cues.append("clusters of sub-threshold transfers converging on a common beneficiary")
    if fam == "shell_layering":
        cues.append("rapid pass-through chains with low balance retention across jurisdictions")
    if fam == "crypto_mixing":
        cues.append("fan-in to a mixing node followed by a decaying peel chain to cash-out")
    if fam == "trade_based":
        cues.append("reciprocal/circular settlement flows between related corporate entities")
    if fam == "wash_trading":
        cues.append("circular round-trip flows with no change in beneficial ownership")
    if fam == "mule_network":
        cues.append("fan-out to many low-balance accounts then fan-in to a single endpoint")
    tactic_cues = {
        "structuring": "amounts persistently just below the reporting threshold",
        "amount_fragmentation": "single payments fragmented into multiple smaller legs",
        "circular_flow": "directed cycles returning value to the origin",
        "peel_chain": "long linear chains with monotonically decaying amounts",
        "dormant_then_burst": "long dormancy followed by coordinated high-velocity bursts",
    }
    for t in spec.obfuscation_tactics:
        if t.value in tactic_cues:
            cues.append(tactic_cues[t.value])
    head = "Head A (GraphSAGE) keys on the local message-passing signature of " + \
           (cues[0] if cues else "the illicit subgraph motif")
    extra = ("; Head B (autoencoder) flags the elevated reconstruction error of this "
             "structure against normal traffic") if (det and det.caught_by_b) else ""
    return head + extra + "."
