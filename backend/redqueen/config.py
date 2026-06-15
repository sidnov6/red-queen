"""Central configuration for RED QUEEN.

Everything tunable lives here so the orchestrator, detector, and adversary read
from one source of truth. Values are deliberately conservative so the full loop
runs on a 24GB M-series Mac without a sustained training burn.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field, asdict
from pathlib import Path

# --------------------------------------------------------------------------- #
#  Paths
# --------------------------------------------------------------------------- #
ROOT = Path(__file__).resolve().parents[2]          # repo root (…/RED QUEEN)
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
SNAPSHOT_DIR = DATA_DIR / "snapshots"
ARTIFACT_DIR = ROOT / "artifacts"
CODEX_DIR = ARTIFACT_DIR / "codex"
VECTOR_DIR = ARTIFACT_DIR / "vectors"
MODEL_DIR = ARTIFACT_DIR / "models"
RUN_DIR = ARTIFACT_DIR / "runs"

for _d in (DATA_DIR, RAW_DIR, SNAPSHOT_DIR, ARTIFACT_DIR, CODEX_DIR, VECTOR_DIR, MODEL_DIR, RUN_DIR):
    _d.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------------------------------- #
#  Device
# --------------------------------------------------------------------------- #
def best_device() -> str:
    try:
        import torch

        if torch.backends.mps.is_available():
            return "mps"
        if torch.cuda.is_available():
            return "cuda"
    except Exception:
        pass
    return "cpu"


# --------------------------------------------------------------------------- #
#  Component configs
# --------------------------------------------------------------------------- #
@dataclass
class DetectorConfig:
    hidden_dim: int = 128
    embed_dim: int = 64
    num_layers: int = 3
    dropout: float = 0.2
    head_a_epochs: int = 30           # initial supervised training
    finetune_epochs: int = 8          # per-generation fine-tune
    lr: float = 5e-3
    weight_decay: float = 5e-4
    focal_gamma: float = 2.0          # imbalance: focal loss focusing parameter
    neighbor_sampling: bool = True
    ae_epochs: int = 30               # Head B graph autoencoder
    ae_finetune_epochs: int = 8
    # detection thresholds (probability / normalised anomaly score)
    head_a_threshold: float = 0.5
    head_b_quantile: float = 0.999    # anomaly flag above this quantile of normal recon error;
                                      # high (selective) = realistic alert budget, not 5% of traffic
    temporal: bool = False            # Phase 4: swap in TGN


@dataclass
class AdversaryConfig:
    population_size: int = 8          # 5–10 personas
    backend: str = "mock"             # "mock" | "anthropic"
    model: str = "claude-opus-4-8"
    temperature: float = 1.0
    rag_k: int = 4                    # retrieved typologies per generation
    seed: int = 1337


@dataclass
class EvolutionConfig:
    elite_fraction: float = 0.25      # top fraction carried over
    tournament_size: int = 3
    mutation_rate: float = 0.5
    crossover_rate: float = 0.3
    novelty_slots: int = 2            # reserved population slots for novelty winners
    novelty_k: int = 5                # kNN for novelty-search distance
    random_immigrants: int = 1        # fresh random schemes per gen to fight collapse


@dataclass
class RefereeConfig:
    backend: str = "mock"             # "mock" | "anthropic"
    w_evasion: float = 0.45
    w_novelty: float = 0.30
    w_realism: float = 0.25
    realism_floor: float = 0.35       # below this → flagged as reward hack
    promote_evasion_min: float = 0.5  # must have been at least partially evasive (≥1 head)
    promote_novelty_min: float = 0.30 # calibrated to the typology-embedding distribution
    promote_realism_min: float = 0.50


@dataclass
class RAGConfig:
    embed_model: str = "all-MiniLM-L6-v2"   # local sentence-transformer
    collection_typologies: str = "typologies"
    collection_codex: str = "codex"
    use_api_embeddings: bool = False


@dataclass
class LoopConfig:
    generations: int = 20
    schemes_per_generation: int = 8   # == population_size after gen 0
    background_nodes: int = 4000      # synthetic licit background per snapshot (when not Elliptic)
    holdout_eval_every: int = 1       # eval real holdout every N generations
    bootstrap_families: int = 2       # how many typology families the detector "already knows"
                                      # at bootstrap; the rest are genuinely novel to it, so the
                                      # adversary can evade early — the seed of the oscillation
    elliptic_bootstrap: bool = True   # also bootstrap Head A on the real Elliptic train split,
                                      # so the frozen-test holdout PR-AUC is a meaningful anchor
    elliptic_bootstrap_epochs: int = 25
    elliptic_replay_epochs: int = 3   # light replay each gen so synthetic fine-tuning doesn't
                                      # catastrophically forget the real-world signal
    seed: int = 1337


@dataclass
class Config:
    detector: DetectorConfig = field(default_factory=DetectorConfig)
    adversary: AdversaryConfig = field(default_factory=AdversaryConfig)
    evolution: EvolutionConfig = field(default_factory=EvolutionConfig)
    referee: RefereeConfig = field(default_factory=RefereeConfig)
    rag: RAGConfig = field(default_factory=RAGConfig)
    loop: LoopConfig = field(default_factory=LoopConfig)
    device: str = field(default_factory=best_device)
    anthropic_api_key: str = field(default_factory=lambda: os.environ.get("ANTHROPIC_API_KEY", ""))

    def to_dict(self) -> dict:
        d = asdict(self)
        d["device"] = self.device
        d.pop("anthropic_api_key", None)   # never serialise secrets
        return d


CONFIG = Config()
