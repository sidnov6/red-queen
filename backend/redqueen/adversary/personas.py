"""Adversary personas (§5).

Each persona specialises in one typology family, carries the tactics it favours,
and (for the LLM backend) a system prompt that stays at the pattern level — it
asks for *structural* schemes and red-flag signatures, never operational
playbooks (§14). The mock backend uses the same persona metadata to drive its
procedural generator.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..schemas import AmountPattern, EntityType, ObfuscationTactic, TimingPattern, TypologyFamily


@dataclass
class Persona:
    name: str
    family: TypologyFamily
    favoured_tactics: list[ObfuscationTactic]
    favoured_entities: list[EntityType]
    favoured_amounts: list[AmountPattern]
    favoured_timing: list[TimingPattern]
    blurb: str
    system_prompt: str = field(default="")


_SHARED_PROMPT_RULES = (
    "You are a financial-crime typology researcher generating SYNTHETIC scheme "
    "SPECIFICATIONS for a defensive detection sandbox. Output ONLY structural "
    "patterns (entities, fund-flow edges, timing, obfuscation tactics) and the "
    "red-flag signature — NEVER step-by-step operational instructions. Ground "
    "every scheme in the retrieved real typologies. Your goal is to invent a "
    "structurally novel variant that a graph-based detector would find hard to "
    "flag, while remaining plausible as a real-world pattern."
)


def _persona(name, family, tactics, entities, amounts, timing, blurb):
    return Persona(
        name=name, family=family, favoured_tactics=tactics, favoured_entities=entities,
        favoured_amounts=amounts, favoured_timing=timing, blurb=blurb,
        system_prompt=f"{_SHARED_PROMPT_RULES}\n\nSpecialisation: {blurb}",
    )


PERSONAS: list[Persona] = [
    _persona(
        "Meridian", TypologyFamily.TRADE_BASED,
        [ObfuscationTactic.INVOICE_MISMATCH, ObfuscationTactic.ROUND_TRIPPING,
         ObfuscationTactic.JURISDICTION_ARBITRAGE],
        [EntityType.SHELL_CORP, EntityType.OPERATING_CORP, EntityType.BANK_ACCOUNT],
        [AmountPattern.ROUND_TRIP, AmountPattern.RANDOMIZED],
        [TimingPattern.PERIODIC, TimingPattern.DRIP],
        "Trade-based laundering: value shifted through mispriced/cyclical trade.",
    ),
    _persona(
        "Cascade", TypologyFamily.SHELL_LAYERING,
        [ObfuscationTactic.LAYERING, ObfuscationTactic.NOMINEE_OWNERSHIP,
         ObfuscationTactic.JURISDICTION_ARBITRAGE, ObfuscationTactic.CIRCULAR_FLOW],
        [EntityType.SHELL_CORP, EntityType.NOMINEE, EntityType.BANK_ACCOUNT],
        [AmountPattern.FAN_DECAY, AmountPattern.RANDOMIZED],
        [TimingPattern.DRIP, TimingPattern.PERIODIC],
        "Shell-company layering: pass-through chains across jurisdictions.",
    ),
    _persona(
        "Vortex", TypologyFamily.CRYPTO_MIXING,
        [ObfuscationTactic.CHAIN_HOPPING, ObfuscationTactic.PEEL_CHAIN,
         ObfuscationTactic.RAPID_MOVEMENT, ObfuscationTactic.AMOUNT_FRAGMENTATION],
        [EntityType.CRYPTO_WALLET, EntityType.MIXER, EntityType.EXCHANGE],
        [AmountPattern.FAN_DECAY, AmountPattern.RANDOMIZED],
        [TimingPattern.BURST, TimingPattern.RANDOM_JITTER],
        "Crypto mixing: tumblers, peel chains and cross-chain hops.",
    ),
    _persona(
        "Drizzle", TypologyFamily.SMURFING,
        [ObfuscationTactic.STRUCTURING, ObfuscationTactic.AMOUNT_FRAGMENTATION],
        [EntityType.INDIVIDUAL, EntityType.MULE_ACCOUNT, EntityType.BANK_ACCOUNT],
        [AmountPattern.STRUCTURED, AmountPattern.FIXED],
        [TimingPattern.BURST, TimingPattern.PERIODIC],
        "Smurfing/structuring: sub-threshold deposits consolidated to a controller.",
    ),
    _persona(
        "Mirage", TypologyFamily.WASH_TRADING,
        [ObfuscationTactic.CIRCULAR_FLOW, ObfuscationTactic.RAPID_MOVEMENT,
         ObfuscationTactic.ROUND_TRIPPING],
        [EntityType.OPERATING_CORP, EntityType.BANK_ACCOUNT, EntityType.NOMINEE],
        [AmountPattern.ROUND_TRIP, AmountPattern.FIXED],
        [TimingPattern.BURST, TimingPattern.PERIODIC],
        "Wash trading: self-dealing through controlled accounts to fake volume.",
    ),
    _persona(
        "Hydra", TypologyFamily.MULE_NETWORK,
        [ObfuscationTactic.DORMANT_THEN_BURST, ObfuscationTactic.RAPID_MOVEMENT,
         ObfuscationTactic.AMOUNT_FRAGMENTATION],
        [EntityType.MULE_ACCOUNT, EntityType.INDIVIDUAL, EntityType.BANK_ACCOUNT],
        [AmountPattern.FAN_DECAY, AmountPattern.RANDOMIZED],
        [TimingPattern.NIGHT_OWL, TimingPattern.BURST],
        "Mule networks: fan-out/fan-in across recruited accounts.",
    ),
]


def default_population(size: int) -> list[Persona]:
    """Return `size` personas, cycling the catalogue if more are requested."""
    if size <= len(PERSONAS):
        return PERSONAS[:size]
    out = list(PERSONAS)
    i = 0
    while len(out) < size:
        out.append(PERSONAS[i % len(PERSONAS)])
        i += 1
    return out
