"""Synthetic legitimate background traffic (AMLSim-style).

This is the "noise" that injected illicit schemes must hide inside. We model a
plausible payment economy: a mix of individuals, merchants, employers and banks,
with community structure, salary/recurring flows, retail spending, and a small
fraction of organic high-degree hubs. No illicit structure is generated here —
that is the adversary's job. Everything is seeded for reproducibility.
"""
from __future__ import annotations

import numpy as np

from ..environment.graph import TxnGraph


def generate_background(
    n_nodes: int = 4000,
    max_timestep: int = 30,
    avg_degree: float = 3.0,
    n_communities: int = 12,
    seed: int = 1337,
) -> TxnGraph:
    rng = np.random.default_rng(seed)

    # assign nodes to communities (e.g. regional/business clusters)
    community = rng.integers(0, n_communities, size=n_nodes)
    # node "wealth" drives amount scale; heavy-tailed
    wealth = rng.lognormal(mean=8.5, sigma=1.0, size=n_nodes)

    node_timesteps = rng.integers(1, max_timestep + 1, size=n_nodes)

    edges = []
    amounts = []
    e_ts = []

    n_edges = int(n_nodes * avg_degree)
    # 85% intra-community, 15% cross-community (realistic locality)
    for _ in range(n_edges):
        src = rng.integers(0, n_nodes)
        if rng.random() < 0.85:
            candidates = np.where(community == community[src])[0]
            if len(candidates) < 2:
                dst = rng.integers(0, n_nodes)
            else:
                dst = candidates[rng.integers(0, len(candidates))]
        else:
            dst = rng.integers(0, n_nodes)
        if dst == src:
            continue
        # amount scaled to payer wealth, lognormal jitter
        amt = float(max(1.0, wealth[src] * rng.lognormal(mean=-1.5, sigma=0.7)))
        ts = int(node_timesteps[src])
        edges.append((src, dst))
        amounts.append(amt)
        e_ts.append(ts)

    # recurring salary flows: a few employer hubs paying many nodes periodically
    n_employers = max(3, n_nodes // 400)
    employers = rng.choice(n_nodes, size=n_employers, replace=False)
    for emp in employers:
        n_emp = rng.integers(10, 40)
        employees = rng.choice(n_nodes, size=min(n_emp, n_nodes), replace=False)
        salary = float(wealth[emp])
        for t in range(1, max_timestep + 1, 4):           # monthly-ish cadence
            for e in employees:
                edges.append((int(emp), int(e)))
                amounts.append(salary * rng.uniform(0.9, 1.1))
                e_ts.append(t)

    edges = np.array(edges, dtype=np.int64)
    amounts = np.array(amounts, dtype=np.float64)
    e_ts = np.array(e_ts, dtype=np.int64)

    # background is "licit" but mostly unlabeled in reality; mark a labeled
    # licit subset so the supervised head has negatives, leave rest unknown.
    labels = np.full(n_nodes, -1, dtype=np.int8)
    labeled_licit = rng.choice(n_nodes, size=int(n_nodes * 0.6), replace=False)
    labels[labeled_licit] = 0

    return TxnGraph(
        n_nodes=n_nodes,
        edges=edges,
        amounts=amounts,
        edge_timesteps=e_ts,
        node_timesteps=node_timesteps,
        labels=labels,
        scheme_ids=[None] * n_nodes,
        has_amounts=True,
    )
