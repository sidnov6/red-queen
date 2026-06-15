"""Real Elliptic Bitcoin dataset — the anti-overfitting anchor (§4, §12).

We auto-download the genuine Elliptic graph through PyTorch Geometric (no Kaggle
login needed), then recompute our *canonical* topological/temporal features on it
so the very same detector weights can score it every generation. Elliptic has no
per-edge amount, so the amount block stays zero — a documented domain gap.

Standard Elliptic temporal split: timesteps 1–34 = train, 35–49 = test. We use
the test-labeled nodes as the frozen holdout and never train on them.
"""
from __future__ import annotations

import numpy as np

from ..config import RAW_DIR
from ..environment.graph import TxnGraph

_CACHE = RAW_DIR / "elliptic_canonical.npz"


def _load_pyg_elliptic():
    from torch_geometric.datasets import EllipticBitcoinDataset

    ds = EllipticBitcoinDataset(root=str(RAW_DIR / "elliptic"))
    return ds[0]


def load_elliptic(force: bool = False) -> dict:
    """Return dict with the full Elliptic TxnGraph + train/test boolean masks.

    Cached as an npz so the (slow) download + parse happens once.
    """
    if _CACHE.exists() and not force:
        z = np.load(_CACHE, allow_pickle=True)
        graph = TxnGraph(
            n_nodes=int(z["n_nodes"]),
            edges=z["edges"],
            amounts=z["amounts"],
            edge_timesteps=z["edge_timesteps"],
            node_timesteps=z["node_timesteps"],
            labels=z["labels"],
            scheme_ids=[None] * int(z["n_nodes"]),
            has_amounts=False,
        )
        return {"graph": graph, "train_mask": z["train_mask"], "test_mask": z["test_mask"]}

    data = _load_pyg_elliptic()
    n = data.num_nodes
    edge_index = data.edge_index.numpy()
    edges = edge_index.T.astype(np.int64)            # (E,2)

    # NOTE: the PyG data.pyg.org mirror ships only the 165 (z-scored) node
    # features — it drops the original txId and timestep columns. We score the
    # holdout purely on recomputed *topology* features, so a real per-node
    # timestep isn't needed; we use a constant (the timestep feature is simply
    # uninformative for this anchor). The illicit/licit labels + masks are intact.
    timesteps = np.ones(n, dtype=np.int64)

    y = data.y.numpy()
    # PyG EllipticBitcoinDataset: y==1 illicit, y==0 licit, unknown via masks.
    train_mask = data.train_mask.numpy()
    test_mask = data.test_mask.numpy()
    labeled = train_mask | test_mask

    labels = np.full(n, -1, dtype=np.int8)
    labels[labeled & (y == 1)] = 1     # illicit
    labels[labeled & (y == 0)] = 0     # licit
    # We must NOT leak the test labels into training: blank them for the working
    # label array; the test_mask carries the truth for evaluation.
    labels_train_only = labels.copy()
    labels_train_only[test_mask] = -1

    edge_ts = timesteps[edges[:, 0]] if len(edges) else np.zeros(0, dtype=np.int64)

    graph = TxnGraph(
        n_nodes=n,
        edges=edges,
        amounts=np.zeros(len(edges), dtype=np.float64),
        edge_timesteps=edge_ts,
        node_timesteps=timesteps,
        labels=labels_train_only,
        scheme_ids=[None] * n,
        has_amounts=False,
    )
    # cache the *full* truth labels for evaluation alongside the masks
    np.savez_compressed(
        _CACHE,
        n_nodes=n, edges=edges, amounts=graph.amounts,
        edge_timesteps=edge_ts, node_timesteps=timesteps,
        labels=labels_train_only, full_labels=labels,
        train_mask=train_mask, test_mask=test_mask,
    )
    out = {"graph": graph, "train_mask": train_mask, "test_mask": test_mask, "full_labels": labels}
    return out


def holdout_truth() -> dict:
    """Return arrays for evaluating the frozen real holdout (test-labeled nodes)."""
    z = np.load(_CACHE, allow_pickle=True)
    return {
        "test_mask": z["test_mask"],
        "full_labels": z["full_labels"] if "full_labels" in z else z["labels"],
    }
