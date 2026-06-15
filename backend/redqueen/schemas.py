"""RED QUEEN — the structured contract every component speaks.

The single most important design decision in the system: the adversary emits a
schema-validated *specification* (not prose), the Scheme Compiler turns that spec
into an executable transaction subgraph, and every downstream component
(detector, referee, evolution, codex) reads the same typed objects. Pydantic
validation is what keeps the LLM's creativity *executable*.

If you change anything here, you change the language the whole system is written in.
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator


# --------------------------------------------------------------------------- #
#  Enumerations — the controlled vocabulary
# --------------------------------------------------------------------------- #
class TypologyFamily(str, Enum):
    """The laundering / manipulation families the adversary personas specialise in."""

    TRADE_BASED = "trade_based"          # invoice mismatch, over/under-invoicing
    SHELL_LAYERING = "shell_layering"    # shell-company chains, round-tripping
    CRYPTO_MIXING = "crypto_mixing"      # mixers, chain-hopping, peel chains
    SMURFING = "smurfing"                # structuring under reporting thresholds
    WASH_TRADING = "wash_trading"        # self-dealing to fake volume
    MULE_NETWORK = "mule_network"        # recruited account fan-in / fan-out


class EntityType(str, Enum):
    INDIVIDUAL = "individual"
    SHELL_CORP = "shell_corp"
    OPERATING_CORP = "operating_corp"
    BANK_ACCOUNT = "bank_account"
    CRYPTO_WALLET = "crypto_wallet"
    EXCHANGE = "exchange"
    MIXER = "mixer"
    MULE_ACCOUNT = "mule_account"
    NOMINEE = "nominee"


class AmountPattern(str, Enum):
    FIXED = "fixed"                      # same amount each hop
    STRUCTURED = "structured"            # just under a reporting threshold
    FAN_DECAY = "fan_decay"              # split & decay across mules
    ROUND_TRIP = "round_trip"            # returns to origin
    RANDOMIZED = "randomized"            # jittered to look organic
    ESCALATING = "escalating"


class TimingPattern(str, Enum):
    BURST = "burst"                      # many txns in a short window
    DRIP = "drip"                        # slow, spread over weeks
    PERIODIC = "periodic"                # regular cadence
    RANDOM_JITTER = "random_jitter"      # deliberately irregular
    NIGHT_OWL = "night_owl"              # off-hours activity


class ObfuscationTactic(str, Enum):
    INVOICE_MISMATCH = "invoice_mismatch"
    ROUND_TRIPPING = "round_tripping"
    LAYERING = "layering"
    STRUCTURING = "structuring"
    CHAIN_HOPPING = "chain_hopping"
    PEEL_CHAIN = "peel_chain"
    RAPID_MOVEMENT = "rapid_movement"
    DORMANT_THEN_BURST = "dormant_then_burst"
    NOMINEE_OWNERSHIP = "nominee_ownership"
    JURISDICTION_ARBITRAGE = "jurisdiction_arbitrage"
    AMOUNT_FRAGMENTATION = "amount_fragmentation"
    CIRCULAR_FLOW = "circular_flow"


# --------------------------------------------------------------------------- #
#  Scheme specification — the adversary's output contract
# --------------------------------------------------------------------------- #
class Entity(BaseModel):
    id: str = Field(..., description="Stable id, unique within the scheme")
    type: EntityType
    jurisdiction: str = Field("XX", description="ISO-ish jurisdiction code; 'XX' = unknown/offshore")
    is_controlled: bool = Field(
        True, description="True if the launderer controls this entity (vs. an unwitting counterparty)"
    )

    @field_validator("id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("entity id must be non-empty")
        return v.strip()


class Flow(BaseModel):
    """A directed fund-movement template between two entities in the scheme."""

    src: str = Field(..., description="source entity id")
    dst: str = Field(..., description="destination entity id")
    amount_pattern: AmountPattern
    timing: TimingPattern
    base_amount: float = Field(10_000.0, gt=0, description="reference amount in the scheme's unit")
    repetitions: int = Field(1, ge=1, le=500, description="how many concrete txns this template expands to")
    note: Optional[str] = None


class SchemeSpec(BaseModel):
    """The validated object an adversary agent must emit. The Compiler consumes it."""

    scheme_id: str = Field(default="", description="filled by the system if blank")
    typology_family: TypologyFamily
    title: str = Field(..., min_length=3, max_length=120)
    entities: list[Entity] = Field(..., min_length=2, max_length=200)
    flows: list[Flow] = Field(..., min_length=1, max_length=2000)
    obfuscation_tactics: list[ObfuscationTactic] = Field(..., min_length=1)
    rationale: str = Field(..., min_length=10, description="grounding: which real typology this echoes")

    # provenance — filled by the evolution controller
    parent_ids: list[str] = Field(default_factory=list)
    generation: int = 0
    persona: str = ""

    @model_validator(mode="after")
    def _flows_reference_known_entities(self) -> "SchemeSpec":
        ids = {e.id for e in self.entities}
        for f in self.flows:
            if f.src not in ids:
                raise ValueError(f"flow.src '{f.src}' not in entities")
            if f.dst not in ids:
                raise ValueError(f"flow.dst '{f.dst}' not in entities")
        if not self.scheme_id:
            self.scheme_id = self.content_hash()
        return self

    def content_hash(self) -> str:
        """Deterministic id from the structural content (ignores provenance fields)."""
        payload = self.model_dump(
            include={"typology_family", "title", "entities", "flows", "obfuscation_tactics"},
            mode="json",
        )
        digest = hashlib.sha1(repr(sorted(payload.items())).encode()).hexdigest()[:12]
        return f"sch_{digest}"

    @property
    def n_entities(self) -> int:
        return len(self.entities)

    @property
    def n_flows(self) -> int:
        return len(self.flows)


# --------------------------------------------------------------------------- #
#  Compiled artefacts — what the Compiler produces for the Environment
# --------------------------------------------------------------------------- #
class CompiledTransaction(BaseModel):
    """One concrete edge injected into the environment graph."""

    txn_id: str
    src_node: int          # index into the environment node table
    dst_node: int
    amount: float
    timestep: int          # discrete time bucket (Elliptic-style)
    scheme_id: str         # provenance back to the scheme
    is_illicit: bool = True


class CompiledScheme(BaseModel):
    scheme_id: str
    spec: SchemeSpec
    node_ids: list[int]                       # environment node indices created for this scheme
    transactions: list[CompiledTransaction]
    feature_vectors: dict[int, list[float]] = Field(default_factory=dict)  # node_id -> features

    @property
    def n_nodes(self) -> int:
        return len(self.node_ids)

    @property
    def n_txns(self) -> int:
        return len(self.transactions)


# --------------------------------------------------------------------------- #
#  Detection & adjudication results
# --------------------------------------------------------------------------- #
class DetectionResult(BaseModel):
    scheme_id: str
    head_a_score: float = Field(..., description="supervised illicit-probability (max over scheme nodes)")
    head_b_score: float = Field(..., description="anomaly / reconstruction-error score (normalised)")
    caught_by_a: bool
    caught_by_b: bool
    node_scores: dict[int, float] = Field(default_factory=dict)

    @property
    def caught(self) -> bool:
        """A scheme is 'caught' if either head flags it."""
        return self.caught_by_a or self.caught_by_b

    @property
    def evaded_both(self) -> bool:
        """The gold case: beat both heads."""
        return not self.caught_by_a and not self.caught_by_b


class Fitness(BaseModel):
    scheme_id: str
    evasion: float = Field(..., ge=0.0, le=1.0)
    novelty: float = Field(..., ge=0.0, le=1.0)
    realism: float = Field(..., ge=0.0, le=1.0)
    total: float = Field(..., description="weighted multi-objective fitness")
    is_reward_hack: bool = Field(False, description="referee flagged a suspected simulator exploit")
    notes: str = ""


# --------------------------------------------------------------------------- #
#  Codex entry — the value output
# --------------------------------------------------------------------------- #
class CodexEntry(BaseModel):
    entry_id: str
    scheme_id: str
    narrative: str
    spec: SchemeSpec
    graph_signature: list[float] = Field(default_factory=list, description="typology embedding")
    detection_rule: str = ""
    closest_precedent: str = "no known precedent"
    precedent_distance: float = 1.0
    generation_discovered: int = 0
    evasion_history: list[bool] = Field(default_factory=list)
    fitness_trace: list[float] = Field(default_factory=list)
    recall_now: float = 0.0
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


__all__ = [
    "TypologyFamily", "EntityType", "AmountPattern", "TimingPattern", "ObfuscationTactic",
    "Entity", "Flow", "SchemeSpec",
    "CompiledTransaction", "CompiledScheme",
    "DetectionResult", "Fitness", "CodexEntry",
]
