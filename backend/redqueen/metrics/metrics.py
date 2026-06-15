"""Metrics that prove it's working (§12).

The headline signal is the *oscillation* of the adversary evasion rate: neither
side should win (flat-line at 0 or 1 = collapse). We also track the frozen-holdout
PR-AUC (anti-overfit anchor), time-to-detection of novel typologies (should fall),
and typology-space coverage (diversity, not just quantity).
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict

import numpy as np


@dataclass
class GenerationMetrics:
    generation: int
    n_schemes: int
    evasion_rate: float                 # fraction that evaded BOTH heads (the "gold" case)
    evasion_pressure: float             # mean multi-objective evasion (0/0.5/1.0) — the
                                        # headline Red Queen signal (partial credit per §5)
    partial_evasion_rate: float         # evaded exactly one head
    catch_rate: float
    mean_head_a: float
    mean_head_b: float
    mean_fitness: float
    mean_novelty: float
    mean_realism: float
    reward_hack_rate: float
    n_promoted: int
    codex_size: int
    holdout_pr_auc: float = float("nan")
    holdout_roc_auc: float = float("nan")
    coverage: float = 0.0               # typology-space coverage (diversity)
    mean_time_to_detection: float = float("nan")

    def to_dict(self) -> dict:
        return asdict(self)


def coverage_score(embeddings: list[np.ndarray]) -> float:
    """Mean pairwise cosine distance — a simple diversity / space-coverage proxy."""
    if len(embeddings) < 2:
        return 0.0
    M = np.stack(embeddings)
    norms = np.linalg.norm(M, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    M = M / norms
    sim = M @ M.T
    n = len(M)
    off = (sim.sum() - np.trace(sim)) / (n * (n - 1))
    return float(np.clip(1.0 - off, 0.0, 1.0))


def time_to_detection(codex_entries) -> float:
    """Avg # of generations a promoted typology evaded before first being caught.

    Falls over a run as the detector hardens against newly invented schemes.
    """
    runs = []
    for e in codex_entries:
        hist = e.evasion_history
        lead = 0
        for ev in hist:
            if ev:
                lead += 1
            else:
                break
        runs.append(lead)
    return float(np.mean(runs)) if runs else float("nan")


@dataclass
class OscillationReport:
    is_oscillating: bool
    sign_changes: int
    amplitude: float
    mean_evasion: float
    verdict: str
    series: list[float] = field(default_factory=list)


def analyze_oscillation(evasion_series: list[float]) -> OscillationReport:
    """Detect the Red Queen signature: sustained oscillation, not collapse."""
    s = np.array(evasion_series, dtype=float)
    if len(s) < 4:
        return OscillationReport(False, 0, 0.0, float(s.mean()) if len(s) else 0.0,
                                 "insufficient data", list(s))
    d = np.diff(s)
    signs = np.sign(d)
    signs = signs[signs != 0]
    sign_changes = int((np.diff(signs) != 0).sum()) if len(signs) > 1 else 0
    amplitude = float(s.max() - s.min())
    mean_ev = float(s.mean())
    collapsed_low = mean_ev < 0.05 and amplitude < 0.1
    collapsed_high = mean_ev > 0.95 and amplitude < 0.1
    oscillating = sign_changes >= max(2, len(s) // 4) and amplitude > 0.12
    if collapsed_low:
        verdict = "COLLAPSE — detector dominates (adversary stopped finding evasions)"
    elif collapsed_high:
        verdict = "COLLAPSE — adversary dominates (detector never catches up)"
    elif oscillating:
        verdict = "RED QUEEN — healthy co-evolutionary oscillation"
    else:
        verdict = "TRANSIENT — not yet a clear oscillation"
    return OscillationReport(oscillating, sign_changes, amplitude, mean_ev, verdict, list(s))
