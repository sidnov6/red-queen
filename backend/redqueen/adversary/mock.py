"""Deterministic mock adversary (the default creative engine).

Implements the same contract as the LLM backend but with a seeded procedural
generator, so the full co-evolutionary loop runs with zero API cost and perfect
reproducibility. Each typology family has a topology builder; a `sophistication`
knob (0..1) controls chain length, fan width, fragmentation, amount proximity to
reporting thresholds and timing irregularity — i.e. how hard the scheme is to
detect. Mutation raises sophistication and grafts tactics; crossover merges the
topology and tactics of two parents. This is enough structure for genuine
selection pressure and a real Red Queen oscillation.
"""
from __future__ import annotations

import numpy as np

from .base import AdversaryBackend
from .personas import Persona
from ..schemas import (
    AmountPattern, Entity, EntityType, Flow, ObfuscationTactic, SchemeSpec,
    TimingPattern, TypologyFamily,
)


def _rng(*parts) -> np.random.Generator:
    seed = abs(hash(parts)) % (2 ** 32)
    return np.random.default_rng(seed)


def _pick(rng, options, n=1):
    idx = rng.choice(len(options), size=min(n, len(options)), replace=False)
    return [options[int(i)] for i in idx]


class MockAdversary(AdversaryBackend):
    name = "mock"

    def __init__(self, base_seed: int = 1337):
        self.base_seed = base_seed
        self._calls = 0          # deterministic per-run nonce → reproducible, yet varied

    def _tick(self) -> int:
        self._calls += 1
        return self._calls

    # ------------------------------------------------------------------ #
    #  Generate
    # ------------------------------------------------------------------ #
    def generate(self, persona: Persona, rag_context: list[dict], generation: int,
                 sophistication: float = 0.3) -> SchemeSpec:
        rng = _rng(self.base_seed, persona.name, generation, round(sophistication, 3),
                   self._tick())
        builder = _BUILDERS[persona.family]
        entities, flows, tactics = builder(persona, sophistication, rng)
        grounding = rag_context[0]["title"] if rag_context else "general AML typology"
        spec = SchemeSpec(
            typology_family=persona.family,
            title=self._title(persona, sophistication, rng),
            entities=entities,
            flows=flows,
            obfuscation_tactics=sorted(set(tactics), key=lambda t: t.value),
            rationale=f"Structural variant grounded in: {grounding}.",
            generation=generation,
            persona=persona.name,
        )
        return spec

    def _title(self, persona, soph, rng):
        adj = _pick(rng, ["layered", "fragmented", "dormant", "circular", "cross-border",
                          "rapid", "nested", "synthetic", "distributed"])[0]
        noun = {
            TypologyFamily.TRADE_BASED: "trade cycle",
            TypologyFamily.SHELL_LAYERING: "shell cascade",
            TypologyFamily.CRYPTO_MIXING: "mixing chain",
            TypologyFamily.SMURFING: "structuring fan",
            TypologyFamily.WASH_TRADING: "wash ring",
            TypologyFamily.MULE_NETWORK: "mule lattice",
        }[persona.family]
        return f"{adj.capitalize()} {noun} (s={soph:.2f})"

    # ------------------------------------------------------------------ #
    #  Mutate — make it sneakier while staying realistic
    # ------------------------------------------------------------------ #
    def mutate(self, spec: SchemeSpec, rag_context: list[dict], generation: int) -> SchemeSpec:
        rng = _rng(self.base_seed, spec.scheme_id, generation, "mut", self._tick())
        persona = _PERSONA_BY_FAMILY[spec.typology_family]
        # raise sophistication: rebuild a more complex variant
        soph = min(1.0, _infer_sophistication(spec) + float(rng.uniform(0.12, 0.28)))
        entities, flows, tactics = _BUILDERS[spec.typology_family](persona, soph, rng)
        # graft an extra obfuscation tactic from the persona palette
        extra = _pick(rng, persona.favoured_tactics)
        tactics = sorted(set(spec.obfuscation_tactics) | set(tactics) | set(extra),
                         key=lambda t: t.value)
        return SchemeSpec(
            typology_family=spec.typology_family,
            title=f"{spec.title.split(' (')[0]} ↑ (s={soph:.2f})",
            entities=entities, flows=flows, obfuscation_tactics=tactics,
            rationale=f"Mutation of {spec.scheme_id}: increased layering/fragmentation.",
            parent_ids=[spec.scheme_id], generation=generation, persona=spec.persona,
        )

    # ------------------------------------------------------------------ #
    #  Crossover — merge two parents' tactics + topology
    # ------------------------------------------------------------------ #
    def crossover(self, a: SchemeSpec, b: SchemeSpec, generation: int) -> SchemeSpec:
        rng = _rng(self.base_seed, a.scheme_id, b.scheme_id, generation, "cx", self._tick())
        # child inherits family of the fitter-looking (larger) parent, tactics from both
        family = a.typology_family if a.n_entities >= b.n_entities else b.typology_family
        persona = _PERSONA_BY_FAMILY[family]
        soph = min(1.0, max(_infer_sophistication(a), _infer_sophistication(b)) + 0.05)
        entities, flows, tactics = _BUILDERS[family](persona, soph, rng)
        merged_tactics = sorted(
            set(a.obfuscation_tactics) | set(b.obfuscation_tactics) | set(tactics),
            key=lambda t: t.value,
        )
        return SchemeSpec(
            typology_family=family,
            title=f"Hybrid {family.value} cross (s={soph:.2f})",
            entities=entities, flows=flows, obfuscation_tactics=merged_tactics,
            rationale=f"Crossover of {a.scheme_id} × {b.scheme_id}: merged obfuscation tactics.",
            parent_ids=[a.scheme_id, b.scheme_id], generation=generation, persona=persona.name,
        )


# --------------------------------------------------------------------------- #
#  Sophistication helpers
# --------------------------------------------------------------------------- #
def _infer_sophistication(spec: SchemeSpec) -> float:
    """Recover the blend level of a spec. Prefer the value recorded in the title
    ('(s=0.42)'); fall back to a degree-based estimate (lower max degree = more
    blended = more sophisticated)."""
    import re
    m = re.search(r"s=([0-9.]+)", spec.title)
    if m:
        try:
            return float(np.clip(float(m.group(1)), 0.0, 1.0))
        except ValueError:
            pass
    deg: dict[str, int] = {}
    for f in spec.flows:
        deg[f.src] = deg.get(f.src, 0) + 1
        deg[f.dst] = deg.get(f.dst, 0) + 1
    max_deg = max(deg.values()) if deg else 2
    blend_from_deg = float(np.clip(1.0 - (max_deg - 2) / 12.0, 0.0, 1.0))
    tactic_bonus = min(len(spec.obfuscation_tactics) / 16.0, 0.2)
    return float(np.clip(0.8 * blend_from_deg + tactic_bonus, 0.0, 1.0))


def _scale(soph: float, lo: int, hi: int) -> int:
    return int(round(lo + (hi - lo) * soph))


# --------------------------------------------------------------------------- #
#  Blending helpers — `blend` (== sophistication) drives EVASIVENESS, not size.
#  At blend→1 a scheme mimics normal traffic: low per-node degree (chains/relay
#  trees instead of star hubs), background-scale amounts, and spread timing — the
#  things that actually defeat a graph detector. At blend→0 it is loud and obvious
#  (hubs, off-scale round amounts, bursts) and trivially caught. So mutation
#  ("make it sneakier") raises blend → genuinely harder to detect.
# --------------------------------------------------------------------------- #
_BG_AMOUNT = 6500.0       # ~ median synthetic background payment


def _amt(rng, blend: float, char: float) -> float:
    """Geometric interp from a family's characteristic amount toward background."""
    val = (char ** (1.0 - blend)) * (_BG_AMOUNT ** blend)
    return float(max(500.0, val * rng.lognormal(0.0, 0.25)))


def _deg_cap(blend: float) -> int:
    return _scale(blend, 12, 3)        # high blend ⇒ tight degree cap


def _timing(blend: float) -> TimingPattern:
    return TimingPattern.BURST if blend < 0.4 else (
        TimingPattern.RANDOM_JITTER if blend < 0.7 else TimingPattern.DRIP)


def _relay_fan(root_id, leaf_ids, cap, mk_relay, flows, amt_fn, timing, ap, reps):
    """Connect root → many leaves without exceeding degree `cap`, by inserting a
    layer of relay nodes (a tree). Returns the relay entities created."""
    if len(leaf_ids) <= cap:
        for lid in leaf_ids:
            flows.append(Flow(src=root_id, dst=lid, amount_pattern=ap, timing=timing,
                              base_amount=amt_fn(), repetitions=reps))
        return []
    n_relays = max(2, min(cap, (len(leaf_ids) + cap - 1) // cap))
    relays = [mk_relay(i) for i in range(n_relays)]
    for r in relays:
        flows.append(Flow(src=root_id, dst=r.id, amount_pattern=ap, timing=timing,
                          base_amount=amt_fn(), repetitions=reps))
    for i, lid in enumerate(leaf_ids):
        flows.append(Flow(src=relays[i % n_relays].id, dst=lid, amount_pattern=ap,
                          timing=timing, base_amount=amt_fn(), repetitions=reps))
    return relays


def _relay_collect(leaf_ids, sink_id, cap, mk_relay, flows, amt_fn, timing, ap, reps):
    """Inverse of _relay_fan: many leaves → sink without exceeding sink in-degree."""
    if len(leaf_ids) <= cap:
        for lid in leaf_ids:
            flows.append(Flow(src=lid, dst=sink_id, amount_pattern=ap, timing=timing,
                              base_amount=amt_fn(), repetitions=reps))
        return []
    n_relays = max(2, min(cap, (len(leaf_ids) + cap - 1) // cap))
    relays = [mk_relay(i) for i in range(n_relays)]
    for i, lid in enumerate(leaf_ids):
        flows.append(Flow(src=lid, dst=relays[i % n_relays].id, amount_pattern=ap,
                          timing=timing, base_amount=amt_fn(), repetitions=reps))
    for r in relays:
        flows.append(Flow(src=r.id, dst=sink_id, amount_pattern=ap, timing=timing,
                          base_amount=amt_fn(), repetitions=reps))
    return relays


# --------------------------------------------------------------------------- #
#  Family topology builders → (entities, flows, tactics)
# --------------------------------------------------------------------------- #
def _build_smurfing(persona, soph, rng):
    # wide & obvious at low blend; narrow + relayed (sub-threshold) at high blend
    n_mules = _scale(soph, 18, 5)
    cap = _deg_cap(soph)
    reps = _scale(soph, 5, 2)
    ap = AmountPattern.STRUCTURED
    timing = _timing(soph)
    boss = Entity(id="controller", type=EntityType.INDIVIDUAL, jurisdiction="DE")
    sink = Entity(id="consolidation", type=EntityType.BANK_ACCOUNT, jurisdiction="DE")
    mules = [Entity(id=f"mule{i}", type=EntityType.MULE_ACCOUNT,
                    jurisdiction=_pick(rng, ["DE", "NL", "PL", "XX"])[0]) for i in range(n_mules)]
    entities = [boss, sink] + mules
    flows = []
    amt = lambda: _amt(rng, soph, 9500.0)
    relays_a = _relay_fan("controller", [m.id for m in mules], cap,
                          lambda i: Entity(id=f"relayA{i}", type=EntityType.MULE_ACCOUNT,
                                           jurisdiction="DE"), flows, amt, timing, ap, reps)
    relays_b = _relay_collect([m.id for m in mules], "consolidation", cap,
                              lambda i: Entity(id=f"relayB{i}", type=EntityType.MULE_ACCOUNT,
                                               jurisdiction="DE"), flows, amt, TimingPattern.DRIP, ap, reps)
    entities += relays_a + relays_b
    tactics = [ObfuscationTactic.STRUCTURING]
    if soph > 0.4:
        tactics.append(ObfuscationTactic.AMOUNT_FRAGMENTATION)
    if soph > 0.7:
        tactics.append(ObfuscationTactic.LAYERING)
    return entities, flows, tactics


def _build_shell_layering(persona, soph, rng):
    chain_len = _scale(soph, 3, 11)        # longer, thinner chains at high blend
    shells = [Entity(id=f"shell{i}", type=EntityType.SHELL_CORP,
                     jurisdiction=_pick(rng, ["LU", "MT", "CY", "XX", "BVI"])[0])
              for i in range(chain_len)]
    origin = Entity(id="origin", type=EntityType.OPERATING_CORP, jurisdiction="DE")
    entities = [origin] + shells
    ap = AmountPattern.RANDOMIZED if soph > 0.4 else AmountPattern.FIXED
    timing = _timing(soph)
    amt = lambda: _amt(rng, soph, 90000.0)
    flows = [Flow(src="origin", dst="shell0", amount_pattern=ap, timing=timing,
                  base_amount=amt(), repetitions=_scale(soph, 3, 1))]
    for i in range(chain_len - 1):
        flows.append(Flow(src=f"shell{i}", dst=f"shell{i+1}", amount_pattern=AmountPattern.FAN_DECAY,
                          timing=timing, base_amount=amt(), repetitions=1))
    tactics = [ObfuscationTactic.LAYERING, ObfuscationTactic.JURISDICTION_ARBITRAGE]
    if soph > 0.45:
        tactics.append(ObfuscationTactic.NOMINEE_OWNERSHIP)
    if soph > 0.6:
        flows.append(Flow(src=f"shell{chain_len-1}", dst="origin", amount_pattern=AmountPattern.ROUND_TRIP,
                          timing=timing, base_amount=amt(), repetitions=1))
        tactics += [ObfuscationTactic.CIRCULAR_FLOW, ObfuscationTactic.ROUND_TRIPPING]
    return entities, flows, tactics


def _build_trade_based(persona, soph, rng):
    n_pairs = _scale(soph, 4, 1)          # fewer, quieter pairs at high blend
    entities, flows, tactics = [], [], [ObfuscationTactic.INVOICE_MISMATCH]
    ap = AmountPattern.RANDOMIZED if soph > 0.4 else AmountPattern.FIXED
    timing = _timing(soph)
    amt = lambda: _amt(rng, soph, 140000.0)
    for p in range(n_pairs):
        a = Entity(id=f"importer{p}", type=EntityType.OPERATING_CORP,
                   jurisdiction=_pick(rng, ["DE", "AE", "HK"])[0])
        b = Entity(id=f"exporter{p}", type=EntityType.SHELL_CORP,
                   jurisdiction=_pick(rng, ["AE", "HK", "XX", "SG"])[0])
        entities += [a, b]
        flows.append(Flow(src=a.id, dst=b.id, amount_pattern=ap, timing=timing,
                          base_amount=amt(), repetitions=_scale(soph, 5, 2), note="over-invoiced payment"))
        flows.append(Flow(src=b.id, dst=a.id, amount_pattern=AmountPattern.ROUND_TRIP, timing=timing,
                          base_amount=amt(), repetitions=_scale(soph, 3, 1), note="settlement/return leg"))
    if soph > 0.5:
        tactics += [ObfuscationTactic.ROUND_TRIPPING, ObfuscationTactic.JURISDICTION_ARBITRAGE]
    if soph > 0.7 and n_pairs >= 2:
        flows.append(Flow(src="exporter0", dst=f"importer{n_pairs-1}", amount_pattern=AmountPattern.ROUND_TRIP,
                          timing=timing, base_amount=amt(), repetitions=1))
        tactics.append(ObfuscationTactic.CIRCULAR_FLOW)
    return entities, flows, tactics


def _build_crypto_mixing(persona, soph, rng):
    n_in = _scale(soph, 12, 3)             # narrower fan-in at high blend
    peel_len = _scale(soph, 3, 9)          # longer peel chain at high blend
    cap = _deg_cap(soph)
    mixer = Entity(id="mixer", type=EntityType.MIXER, jurisdiction="XX")
    exchange = Entity(id="cashout", type=EntityType.EXCHANGE, jurisdiction=_pick(rng, ["XX", "SC", "VG"])[0])
    sources = [Entity(id=f"w_in{i}", type=EntityType.CRYPTO_WALLET, jurisdiction="XX") for i in range(n_in)]
    peels = [Entity(id=f"peel{i}", type=EntityType.CRYPTO_WALLET, jurisdiction="XX") for i in range(peel_len)]
    entities = [mixer, exchange] + sources + peels
    flows = []
    amt = lambda: _amt(rng, soph, 25000.0)
    relays = _relay_collect([s.id for s in sources], "mixer", cap,
                            lambda i: Entity(id=f"hop{i}", type=EntityType.CRYPTO_WALLET, jurisdiction="XX"),
                            flows, amt, _timing(soph), AmountPattern.RANDOMIZED, _scale(soph, 2, 1))
    entities += relays
    flows.append(Flow(src="mixer", dst="peel0", amount_pattern=AmountPattern.FAN_DECAY,
                      timing=TimingPattern.RANDOM_JITTER, base_amount=amt(), repetitions=1))
    for i in range(peel_len - 1):
        flows.append(Flow(src=f"peel{i}", dst=f"peel{i+1}", amount_pattern=AmountPattern.FAN_DECAY,
                          timing=TimingPattern.RANDOM_JITTER, base_amount=amt(), repetitions=1))
    flows.append(Flow(src=f"peel{peel_len-1}", dst="cashout", amount_pattern=AmountPattern.STRUCTURED,
                      timing=_timing(soph), base_amount=_amt(rng, soph, 9500.0), repetitions=_scale(soph, 6, 2)))
    tactics = [ObfuscationTactic.PEEL_CHAIN, ObfuscationTactic.RAPID_MOVEMENT]
    if soph > 0.4:
        tactics.append(ObfuscationTactic.CHAIN_HOPPING)
    if soph > 0.6:
        tactics.append(ObfuscationTactic.AMOUNT_FRAGMENTATION)
    return entities, flows, tactics


def _build_wash_trading(persona, soph, rng):
    ring_size = _scale(soph, 4, 9)         # longer ring at high blend (lower per-node degree share)
    accs = [Entity(id=f"acct{i}", type=EntityType.OPERATING_CORP,
                   jurisdiction=_pick(rng, ["DE", "XX", "CY"])[0]) for i in range(ring_size)]
    entities = list(accs)
    flows = []
    reps = _scale(soph, 10, 3)
    amt = lambda: _amt(rng, soph, 45000.0)
    ap = AmountPattern.ROUND_TRIP if soph < 0.5 else AmountPattern.RANDOMIZED
    for i in range(ring_size):
        j = (i + 1) % ring_size
        flows.append(Flow(src=accs[i].id, dst=accs[j].id, amount_pattern=ap, timing=_timing(soph),
                          base_amount=amt(), repetitions=reps))
    tactics = [ObfuscationTactic.CIRCULAR_FLOW, ObfuscationTactic.ROUND_TRIPPING]
    if soph > 0.5:
        tactics.append(ObfuscationTactic.RAPID_MOVEMENT)
    return entities, flows, tactics


def _build_mule_network(persona, soph, rng):
    fan = _scale(soph, 16, 5)              # narrower fan, relayed, at high blend
    cap = _deg_cap(soph)
    source = Entity(id="source", type=EntityType.INDIVIDUAL, jurisdiction="DE")
    endpoint = Entity(id="endpoint", type=EntityType.BANK_ACCOUNT, jurisdiction=_pick(rng, ["XX", "PL", "RO"])[0])
    mules = [Entity(id=f"mule{i}", type=EntityType.MULE_ACCOUNT,
                    jurisdiction=_pick(rng, ["DE", "NL", "PL", "XX"])[0]) for i in range(fan)]
    entities = [source, endpoint] + mules
    flows = []
    amt = lambda: _amt(rng, soph, 6000.0)
    relays_a = _relay_fan("source", [m.id for m in mules], cap,
                          lambda i: Entity(id=f"layA{i}", type=EntityType.MULE_ACCOUNT, jurisdiction="DE"),
                          flows, amt, _timing(soph), AmountPattern.FAN_DECAY, _scale(soph, 2, 1))
    relays_b = _relay_collect([m.id for m in mules], "endpoint", cap,
                              lambda i: Entity(id=f"layB{i}", type=EntityType.MULE_ACCOUNT, jurisdiction="XX"),
                              flows, amt, TimingPattern.RANDOM_JITTER, AmountPattern.RANDOMIZED, _scale(soph, 2, 1))
    entities += relays_a + relays_b
    tactics = [ObfuscationTactic.RAPID_MOVEMENT, ObfuscationTactic.AMOUNT_FRAGMENTATION]
    if soph > 0.5:
        tactics.append(ObfuscationTactic.DORMANT_THEN_BURST)
    return entities, flows, tactics


_BUILDERS = {
    TypologyFamily.SMURFING: _build_smurfing,
    TypologyFamily.SHELL_LAYERING: _build_shell_layering,
    TypologyFamily.TRADE_BASED: _build_trade_based,
    TypologyFamily.CRYPTO_MIXING: _build_crypto_mixing,
    TypologyFamily.WASH_TRADING: _build_wash_trading,
    TypologyFamily.MULE_NETWORK: _build_mule_network,
}

# late import to avoid cycle
from .personas import PERSONAS  # noqa: E402
_PERSONA_BY_FAMILY = {p.family: p for p in PERSONAS}
