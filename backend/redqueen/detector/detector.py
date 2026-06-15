"""Detector ensemble (Component 4).

Wraps Head A (supervised) + Head B (anomaly) into one object that the loop
drives: bootstrap once, then every generation (a) score freshly-injected schemes
*before* learning them — that measures evasion — and (b) fine-tune on the
augmented labelled pool while re-fitting Head B's normal model. The feature
standardisation is frozen at bootstrap so the space stays comparable across
generations and transferable to the real Elliptic holdout.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import torch

from ..config import DetectorConfig
from ..schemas import DetectionResult
from .heads import GraphAutoEncoder, GraphSAGEClassifier, focal_loss


class Detector:
    def __init__(self, in_dim: int, cfg: DetectorConfig, device: str = "cpu"):
        self.cfg = cfg
        self.device = device
        self.in_dim = in_dim
        self.head_a = GraphSAGEClassifier(in_dim, cfg.hidden_dim, cfg.num_layers, cfg.dropout).to(device)
        self.head_b = GraphAutoEncoder(in_dim, cfg.hidden_dim, cfg.embed_dim, cfg.dropout).to(device)
        self.feat_mean: np.ndarray | None = None
        self.feat_std: np.ndarray | None = None
        self.ae_threshold: float = 1.0
        self.ae_error_scale: float = 1.0
        self._fitted = False

    # ------------------------------------------------------------------ #
    #  Standardisation (frozen at bootstrap)
    # ------------------------------------------------------------------ #
    def fit_standardizer(self, graph):
        _, self.feat_mean, self.feat_std = graph.compute_features()

    def _data(self, graph):
        data, _, _ = graph.to_pyg(self.feat_mean, self.feat_std)
        return data.to(self.device)

    def prepare_data(self, graph):
        """Public: build a standardised PyG tensor once so callers can cache it
        (e.g. the 203k-node Elliptic graph, recomputed only once per run)."""
        return self._data(graph)

    # ------------------------------------------------------------------ #
    #  Head A — supervised training
    # ------------------------------------------------------------------ #
    def _train_head_a(self, data, epochs: int):
        labels = data.label_raw
        mask = labels >= 0
        if mask.sum() == 0:
            return []
        y = labels.clamp(min=0)
        n_pos = int((y[mask] == 1).sum())
        n_neg = int((y[mask] == 0).sum())
        w = torch.tensor(
            [1.0, max(1.0, n_neg / max(n_pos, 1))], dtype=torch.float32, device=self.device
        )
        opt = torch.optim.Adam(self.head_a.parameters(), lr=self.cfg.lr,
                               weight_decay=self.cfg.weight_decay)
        losses = []
        self.head_a.train()
        for _ in range(epochs):
            opt.zero_grad()
            logits = self.head_a(data.x, data.edge_index)
            loss = focal_loss(logits[mask], y[mask], gamma=self.cfg.focal_gamma, weight=w)
            loss.backward()
            opt.step()
            losses.append(loss.item())
        return losses

    # ------------------------------------------------------------------ #
    #  Head B — autoencoder on the "normal" (licit/unknown) population
    # ------------------------------------------------------------------ #
    def _train_head_b(self, data, epochs: int):
        normal_mask = data.label_raw != 1          # treat non-illicit as normal
        opt = torch.optim.Adam(self.head_b.parameters(), lr=self.cfg.lr,
                               weight_decay=self.cfg.weight_decay)
        losses = []
        self.head_b.train()
        for _ in range(epochs):
            opt.zero_grad()
            x_hat, _ = self.head_b(data.x, data.edge_index)
            err = GraphAutoEncoder.recon_error(data.x, x_hat)
            loss = err[normal_mask].mean()
            loss.backward()
            opt.step()
            losses.append(loss.item())
        # refit the normal-error distribution → anomaly threshold
        self.head_b.eval()
        with torch.no_grad():
            x_hat, _ = self.head_b(data.x, data.edge_index)
            err = GraphAutoEncoder.recon_error(data.x, x_hat)[normal_mask].cpu().numpy()
        self.ae_error_scale = float(np.median(err) + 1e-6)
        self.ae_threshold = float(np.quantile(err, self.cfg.head_b_quantile))
        return losses

    # ------------------------------------------------------------------ #
    #  Public training entry points
    # ------------------------------------------------------------------ #
    def bootstrap(self, graph):
        if self.feat_mean is None:
            self.fit_standardizer(graph)
        data = self._data(graph)
        la = self._train_head_a(data, self.cfg.head_a_epochs)
        lb = self._train_head_b(data, self.cfg.ae_epochs)
        self._fitted = True
        return {"head_a_loss": la, "head_b_loss": lb}

    def finetune(self, graph):
        data = self._data(graph)
        la = self._train_head_a(data, self.cfg.finetune_epochs)
        lb = self._train_head_b(data, self.cfg.ae_finetune_epochs)
        return {"head_a_loss": la, "head_b_loss": lb}

    def train_supervised_on(self, graph, epochs: int):
        """Train Head A on an arbitrary labelled graph (real Elliptic bootstrap /
        replay). Head B is left untouched — its 'normal' model is the synthetic
        environment, not the real graph."""
        return self._train_head_a(self._data(graph), epochs)

    def train_supervised_on_data(self, data, epochs: int):
        """Same, but on a pre-built (cached) PyG tensor."""
        return self._train_head_a(data, epochs)

    # ------------------------------------------------------------------ #
    #  Scoring
    # ------------------------------------------------------------------ #
    @torch.no_grad()
    def _node_scores(self, data):
        self.head_a.eval(); self.head_b.eval()
        probs = torch.softmax(self.head_a(data.x, data.edge_index), dim=1)[:, 1]
        x_hat, _ = self.head_b(data.x, data.edge_index)
        err = GraphAutoEncoder.recon_error(data.x, x_hat)
        return probs.cpu().numpy(), err.cpu().numpy()

    def score_schemes(self, env) -> dict[str, DetectionResult]:
        """Score every injected scheme on the current working graph."""
        data = self._data(env.graph)
        probs, err = self._node_scores(data)
        results: dict[str, DetectionResult] = {}
        for scheme_id, idxs in env.scheme_index.items():
            idxs = np.array(idxs)
            a = float(probs[idxs].max()) if len(idxs) else 0.0
            node_err = err[idxs] if len(idxs) else np.array([0.0])
            b_norm = float((node_err / self.ae_error_scale).max())
            caught_a = a >= self.cfg.head_a_threshold
            caught_b = float(node_err.max()) > self.ae_threshold
            results[scheme_id] = DetectionResult(
                scheme_id=scheme_id,
                head_a_score=a,
                head_b_score=min(b_norm, 50.0),
                caught_by_a=bool(caught_a),
                caught_by_b=bool(caught_b),
                node_scores={int(i): float(probs[i]) for i in idxs},
            )
        return results

    # ------------------------------------------------------------------ #
    #  Frozen real-data holdout (anti-overfit anchor)
    # ------------------------------------------------------------------ #
    @torch.no_grad()
    def evaluate_holdout(self, graph, test_mask: np.ndarray, full_labels: np.ndarray) -> dict:
        return self.evaluate_holdout_data(self._data(graph), test_mask, full_labels)

    @torch.no_grad()
    def evaluate_holdout_data(self, data, test_mask: np.ndarray, full_labels: np.ndarray) -> dict:
        from sklearn.metrics import average_precision_score, roc_auc_score

        probs, _ = self._node_scores(data)
        m = test_mask & (full_labels >= 0)
        y = full_labels[m]
        p = probs[m]
        if y.sum() == 0 or y.sum() == len(y):
            return {"pr_auc": float("nan"), "roc_auc": float("nan"), "n": int(m.sum())}
        return {
            "pr_auc": float(average_precision_score(y, p)),
            "roc_auc": float(roc_auc_score(y, p)),
            "n": int(m.sum()),
            "n_illicit": int(y.sum()),
        }

    # ------------------------------------------------------------------ #
    #  Persistence
    # ------------------------------------------------------------------ #
    def save(self, path: Path):
        torch.save({
            "head_a": self.head_a.state_dict(),
            "head_b": self.head_b.state_dict(),
            "feat_mean": self.feat_mean,
            "feat_std": self.feat_std,
            "ae_threshold": self.ae_threshold,
            "ae_error_scale": self.ae_error_scale,
            "in_dim": self.in_dim,
        }, path)

    def load(self, path: Path):
        ckpt = torch.load(path, map_location=self.device, weights_only=False)
        self.head_a.load_state_dict(ckpt["head_a"])
        self.head_b.load_state_dict(ckpt["head_b"])
        self.feat_mean = ckpt["feat_mean"]
        self.feat_std = ckpt["feat_std"]
        self.ae_threshold = ckpt["ae_threshold"]
        self.ae_error_scale = ckpt["ae_error_scale"]
        self._fitted = True
