"""Environment (Component 3).

Holds the synthetic legitimate background and injects compiled illicit subgraphs
into it, stitching each subgraph to real background nodes via its anchor points so
it doesn't float as an obvious isolated island. Tracks which global node indices
belong to which scheme so the detector's per-scheme verdict can be read off.
"""
from __future__ import annotations

import numpy as np

from ..schemas import CompiledScheme
from .graph import TxnGraph


class Environment:
    def __init__(self, background: TxnGraph, seed: int = 1337):
        self.background = background
        self.max_timestep = int(background.node_timesteps.max()) if background.n_nodes else 30
        self.rng = np.random.default_rng(seed)
        self.reset()

    def reset(self):
        """Fresh working graph = pristine background, no injected schemes."""
        self.graph = self.background.copy()
        self.scheme_index: dict[str, list[int]] = {}
        return self

    @property
    def licit_background_nodes(self) -> np.ndarray:
        return np.where(self.background.labels >= 0)[0]

    def inject(self, compiled: CompiledScheme) -> list[int]:
        """Add a scheme's nodes + edges to the working graph; return global node ids."""
        k = compiled.n_nodes
        node_ts = compiled.__dict__.get("_node_timesteps", np.ones(k, dtype=np.int64))
        labels = np.ones(k, dtype=np.int8)             # injected scheme nodes are illicit

        new_ids = self.graph.add_nodes(k, node_ts, labels, compiled.scheme_id)
        offset = int(new_ids[0])

        # scheme-internal edges (local indices → global)
        if compiled.transactions:
            edges = np.array([[t.src_node + offset, t.dst_node + offset]
                              for t in compiled.transactions], dtype=np.int64)
            amounts = np.array([t.amount for t in compiled.transactions], dtype=np.float64)
            ets = np.array([t.timestep for t in compiled.transactions], dtype=np.int64)
            self.graph.add_edges(edges, amounts, ets)

        # stitch anchors into legitimate background traffic
        self._wire_anchors(compiled, offset)

        self.scheme_index[compiled.scheme_id] = list(map(int, new_ids))
        return list(map(int, new_ids))

    def _wire_anchors(self, compiled: CompiledScheme, offset: int):
        anchors = compiled.__dict__.get("_anchors", [])
        bg = self.licit_background_nodes
        if len(bg) == 0:
            return
        base_amt = float(np.median([t.amount for t in compiled.transactions])) if compiled.transactions else 5000.0
        new_e, new_a, new_t = [], [], []
        for local_idx, direction in anchors:
            g = local_idx + offset
            ts = int(self.graph.node_timesteps[g])
            n_links = int(self.rng.integers(1, 3))
            for _ in range(n_links):
                bnode = int(self.rng.choice(bg))
                amt = base_amt * float(self.rng.uniform(0.7, 1.3))
                if direction in ("in", "both"):
                    new_e.append((bnode, g)); new_a.append(amt); new_t.append(ts)
                if direction in ("out", "both"):
                    new_e.append((g, bnode)); new_a.append(amt); new_t.append(ts)
        if new_e:
            self.graph.add_edges(np.array(new_e, dtype=np.int64),
                                 np.array(new_a, dtype=np.float64),
                                 np.array(new_t, dtype=np.int64))

    def inject_many(self, compiled_list: list[CompiledScheme]) -> dict[str, list[int]]:
        for c in compiled_list:
            self.inject(c)
        return self.scheme_index

    def to_pyg(self, mean=None, std=None):
        return self.graph.to_pyg(mean, std)

    def stats(self) -> dict:
        s = self.graph.stats()
        s["n_schemes_injected"] = len(self.scheme_index)
        return s
