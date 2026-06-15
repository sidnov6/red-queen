"""TxnGraph — the in-memory transaction graph the whole system mutates.

A thin, array-backed representation (not networkx) so it scales and converts to
PyTorch Geometric cheaply. Nodes carry a timestep, an illicit label (-1 unknown,
0 licit, 1 illicit) and an optional scheme_id provenance string. Edges carry an
amount and a timestep.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..data.features import compute_node_features, standardize


@dataclass
class TxnGraph:
    n_nodes: int
    edges: np.ndarray                      # (E, 2) int64 directed (src, dst)
    amounts: np.ndarray                    # (E,) float64
    edge_timesteps: np.ndarray             # (E,) int64
    node_timesteps: np.ndarray             # (n_nodes,) int64
    labels: np.ndarray                     # (n_nodes,) int8  in {-1,0,1}
    scheme_ids: list[str | None] = field(default_factory=list)
    has_amounts: bool = True               # False for Elliptic (amount block zeroed)

    def __post_init__(self):
        if not self.scheme_ids:
            self.scheme_ids = [None] * self.n_nodes

    # ---- derived masks ------------------------------------------------- #
    @property
    def illicit_mask(self) -> np.ndarray:
        return self.labels == 1

    @property
    def licit_mask(self) -> np.ndarray:
        return self.labels == 0

    @property
    def labeled_mask(self) -> np.ndarray:
        return self.labels >= 0

    def scheme_node_indices(self, scheme_id: str) -> list[int]:
        return [i for i, s in enumerate(self.scheme_ids) if s == scheme_id]

    # ---- feature computation ------------------------------------------ #
    def compute_features(self, mean=None, std=None):
        feats = compute_node_features(
            n_nodes=self.n_nodes,
            edges=self.edges,
            timesteps=self.node_timesteps,
            amounts=self.amounts if self.has_amounts else None,
            max_timestep=int(self.node_timesteps.max()) if self.n_nodes else 1,
        )
        return standardize(feats, mean, std)

    # ---- PyG conversion ------------------------------------------------ #
    def to_pyg(self, mean=None, std=None):
        import torch
        from torch_geometric.data import Data

        feats, mean, std = self.compute_features(mean, std)
        x = torch.tensor(feats, dtype=torch.float32)
        if len(self.edges):
            edge_index = torch.tensor(self.edges.T.copy(), dtype=torch.long)
        else:
            edge_index = torch.zeros((2, 0), dtype=torch.long)
        y = torch.tensor(np.maximum(self.labels, 0), dtype=torch.long)  # unknown→0 for indexing
        data = Data(x=x, edge_index=edge_index, y=y)
        data.label_raw = torch.tensor(self.labels, dtype=torch.long)
        data.node_timestep = torch.tensor(self.node_timesteps, dtype=torch.long)
        return data, mean, std

    # ---- merge (inject a scheme subgraph) ------------------------------ #
    def add_nodes(self, k: int, timesteps: np.ndarray, labels: np.ndarray,
                  scheme_id: str | None) -> np.ndarray:
        """Append k nodes; return their new indices."""
        start = self.n_nodes
        self.n_nodes += k
        self.node_timesteps = np.concatenate([self.node_timesteps, timesteps.astype(np.int64)])
        self.labels = np.concatenate([self.labels, labels.astype(np.int8)])
        self.scheme_ids.extend([scheme_id] * k)
        return np.arange(start, start + k)

    def add_edges(self, new_edges: np.ndarray, new_amounts: np.ndarray,
                  new_timesteps: np.ndarray):
        if new_edges.size == 0:
            return
        self.edges = np.vstack([self.edges, new_edges.astype(np.int64)]) if len(self.edges) \
            else new_edges.astype(np.int64)
        self.amounts = np.concatenate([self.amounts, new_amounts.astype(np.float64)])
        self.edge_timesteps = np.concatenate([self.edge_timesteps, new_timesteps.astype(np.int64)])

    def copy(self) -> "TxnGraph":
        return TxnGraph(
            n_nodes=self.n_nodes,
            edges=self.edges.copy(),
            amounts=self.amounts.copy(),
            edge_timesteps=self.edge_timesteps.copy(),
            node_timesteps=self.node_timesteps.copy(),
            labels=self.labels.copy(),
            scheme_ids=list(self.scheme_ids),
            has_amounts=self.has_amounts,
        )

    def stats(self) -> dict:
        return {
            "n_nodes": int(self.n_nodes),
            "n_edges": int(len(self.edges)),
            "n_illicit": int(self.illicit_mask.sum()),
            "n_licit": int(self.licit_mask.sum()),
            "n_unknown": int((self.labels == -1).sum()),
            "max_timestep": int(self.node_timesteps.max()) if self.n_nodes else 0,
        }
