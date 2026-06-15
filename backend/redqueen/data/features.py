"""Canonical node-feature extraction.

The crux that makes the whole system coherent: ONE feature function, computed
identically on (a) the synthetic working environment we inject schemes into and
(b) the real Elliptic holdout we anchor against. Because both graphs are scored
by the *same* detector weights, the features must be domain-agnostic — so they
are purely graph-topological + temporal, plus an amount block that the synthetic
environment fills and Elliptic leaves at zero (a documented, benign domain gap).

Implemented on scipy sparse adjacency so it scales to Elliptic's ~200k nodes.
"""
from __future__ import annotations

import numpy as np
import scipy.sparse as sp

# Canonical feature order — DO NOT reorder without retraining everything.
FEATURE_NAMES = [
    "log_in_deg",
    "log_out_deg",
    "log_total_deg",
    "in_out_ratio",
    "log_2hop_in",
    "log_2hop_out",
    "reciprocity",
    "avg_in_neighbor_out_deg",
    "avg_out_neighbor_in_deg",
    "pagerank_z",
    "timestep_norm",
    "is_source",          # out>0, in==0   (funds entry point)
    "is_sink",            # in>0, out==0   (funds exit point)
    "is_passthrough",     # in≈out degree  (layering hop)
    # --- amount block (synthetic env only; zero on Elliptic) ---
    "log_total_in_amt",
    "log_total_out_amt",
    "log_mean_amt",
    "amt_cv",             # coefficient of variation (timing/amount regularity)
    "log_max_amt",
    "balance_ratio",      # (in-out)/(in+out)
]
FEATURE_DIM = len(FEATURE_NAMES)
N_TOPO = 14  # first N_TOPO features are domain-agnostic topological/temporal


def _safe_log1p(x: np.ndarray) -> np.ndarray:
    return np.log1p(np.maximum(x, 0.0))


def _pagerank(adj: sp.csr_matrix, damping: float = 0.85, iters: int = 40) -> np.ndarray:
    """Power-iteration PageRank on a sparse adjacency (scales to ~1e6 nodes)."""
    n = adj.shape[0]
    if n == 0:
        return np.zeros(0, dtype=np.float32)
    out_deg = np.asarray(adj.sum(axis=1)).ravel()
    dangling = out_deg == 0
    # column-stochastic transition: normalise each row by out-degree
    inv = np.zeros(n, dtype=np.float64)
    nz = ~dangling
    inv[nz] = 1.0 / out_deg[nz]
    M = adj.multiply(inv[:, None]).tocsr()  # row-normalised
    r = np.full(n, 1.0 / n, dtype=np.float64)
    teleport = (1.0 - damping) / n
    for _ in range(iters):
        dangling_mass = damping * r[dangling].sum() / n
        r_new = teleport + dangling_mass + damping * (M.T @ r)
        s = r_new.sum()
        if s > 0:
            r_new /= s
        if np.abs(r_new - r).sum() < 1e-9:
            r = r_new
            break
        r = r_new
    return r.astype(np.float32)


def compute_node_features(
    n_nodes: int,
    edges: np.ndarray,          # shape (E, 2) int — directed (src, dst)
    timesteps: np.ndarray,      # shape (n_nodes,) int
    amounts: np.ndarray | None = None,   # shape (E,) float — synthetic only
    max_timestep: int | None = None,
) -> np.ndarray:
    """Return an (n_nodes, FEATURE_DIM) float32 matrix in canonical order."""
    feats = np.zeros((n_nodes, FEATURE_DIM), dtype=np.float32)
    if n_nodes == 0:
        return feats

    if edges.size == 0:
        edges = np.zeros((0, 2), dtype=np.int64)
    src = edges[:, 0].astype(np.int64)
    dst = edges[:, 1].astype(np.int64)
    E = len(src)

    data = np.ones(E, dtype=np.float64)
    adj = sp.csr_matrix((data, (src, dst)), shape=(n_nodes, n_nodes))
    adj_bin = (adj > 0).astype(np.float64)

    in_deg = np.asarray(adj.sum(axis=0)).ravel()
    out_deg = np.asarray(adj.sum(axis=1)).ravel()
    total_deg = in_deg + out_deg

    feats[:, 0] = _safe_log1p(in_deg)
    feats[:, 1] = _safe_log1p(out_deg)
    feats[:, 2] = _safe_log1p(total_deg)
    feats[:, 3] = (out_deg + 1.0) / (in_deg + 1.0)

    # 2-hop reachable counts via squared binary adjacency (capped, scalable)
    two_in = np.asarray((adj_bin @ adj_bin).sum(axis=0)).ravel()
    two_out = np.asarray((adj_bin @ adj_bin).sum(axis=1)).ravel()
    feats[:, 4] = _safe_log1p(two_in)
    feats[:, 5] = _safe_log1p(two_out)

    # reciprocity: fraction of out-neighbours that also point back
    recip = adj_bin.multiply(adj_bin.T)
    recip_cnt = np.asarray(recip.sum(axis=1)).ravel()
    feats[:, 6] = recip_cnt / np.maximum(out_deg, 1.0)

    # neighbour-degree mixing
    out_deg_safe = np.maximum(out_deg, 1.0)[:, None]
    in_deg_safe = np.maximum(in_deg, 1.0)[:, None]
    # avg out-degree of in-neighbours
    avg_in_nb_out = np.asarray(adj_bin.T @ out_deg[:, None]).ravel() / np.maximum(in_deg, 1.0)
    avg_out_nb_in = np.asarray(adj_bin @ in_deg[:, None]).ravel() / np.maximum(out_deg, 1.0)
    feats[:, 7] = _safe_log1p(avg_in_nb_out)
    feats[:, 8] = _safe_log1p(avg_out_nb_in)

    # pagerank (z-scored)
    pr = _pagerank(adj_bin.tocsr())
    pr_std = pr.std() if pr.std() > 0 else 1.0
    feats[:, 9] = (pr - pr.mean()) / pr_std

    # timestep
    mt = float(max_timestep if max_timestep is not None else (timesteps.max() if len(timesteps) else 1))
    mt = max(mt, 1.0)
    feats[:, 10] = timesteps.astype(np.float32) / mt

    # role indicators
    feats[:, 11] = ((out_deg > 0) & (in_deg == 0)).astype(np.float32)
    feats[:, 12] = ((in_deg > 0) & (out_deg == 0)).astype(np.float32)
    feats[:, 13] = ((in_deg > 0) & (out_deg > 0) &
                    (np.abs(in_deg - out_deg) <= 1)).astype(np.float32)

    # --- amount block (synthetic only) ---
    if amounts is not None and E > 0:
        amt = amounts.astype(np.float64)
        total_in_amt = np.bincount(dst, weights=amt, minlength=n_nodes)
        total_out_amt = np.bincount(src, weights=amt, minlength=n_nodes)
        deg_for_mean = np.maximum(total_deg, 1.0)
        mean_amt = (total_in_amt + total_out_amt) / deg_for_mean
        # per-node amount spread (coefficient of variation over incident edges)
        sq_out = np.bincount(src, weights=amt ** 2, minlength=n_nodes)
        sq_in = np.bincount(dst, weights=amt ** 2, minlength=n_nodes)
        ex2 = (sq_in + sq_out) / deg_for_mean
        var = np.maximum(ex2 - mean_amt ** 2, 0.0)
        cv = np.sqrt(var) / np.maximum(mean_amt, 1e-6)
        max_amt = np.zeros(n_nodes)
        np.maximum.at(max_amt, src, amt)
        np.maximum.at(max_amt, dst, amt)

        feats[:, 14] = _safe_log1p(total_in_amt)
        feats[:, 15] = _safe_log1p(total_out_amt)
        feats[:, 16] = _safe_log1p(mean_amt)
        feats[:, 17] = np.clip(cv, 0, 10)
        feats[:, 18] = _safe_log1p(max_amt)
        denom = np.maximum(total_in_amt + total_out_amt, 1e-6)
        feats[:, 19] = (total_in_amt - total_out_amt) / denom

    return np.nan_to_num(feats, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)


def standardize(feats: np.ndarray, mean: np.ndarray | None = None,
                std: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Z-score features. Fit (mean,std) if not provided; otherwise apply them."""
    if mean is None or std is None:
        mean = feats.mean(axis=0)
        std = feats.std(axis=0)
        std[std == 0] = 1.0
    out = (feats - mean) / std
    return out.astype(np.float32), mean, std
