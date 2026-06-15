"""The two neural heads (§4).

Head A — inductive GraphSAGE node classifier (generalises to newly injected
subgraphs it never trained on; transductive models can't, which is disqualifying
here). Trained with focal loss to survive the <1% illicit imbalance.

Head B — a GraphSAGE autoencoder. Per-node feature-reconstruction error is the
anomaly score: structure the model has never seen reconstructs poorly, which is
exactly how it flags unknown-unknowns before any label exists.
"""
from __future__ import annotations

import torch
import torch.nn as nn
import torch.nn.functional as F
from torch_geometric.nn import SAGEConv


class GraphSAGEClassifier(nn.Module):
    """Head A — supervised licit/illicit node classifier."""

    def __init__(self, in_dim: int, hidden_dim: int = 128, num_layers: int = 3,
                 dropout: float = 0.2):
        super().__init__()
        self.convs = nn.ModuleList()
        self.norms = nn.ModuleList()
        dims = [in_dim] + [hidden_dim] * (num_layers - 1)
        for i in range(num_layers - 1):
            self.convs.append(SAGEConv(dims[i], dims[i + 1]))
            self.norms.append(nn.LayerNorm(dims[i + 1]))
        self.convs.append(SAGEConv(dims[-1], hidden_dim))
        self.norms.append(nn.LayerNorm(hidden_dim))
        self.head = nn.Linear(hidden_dim, 2)
        self.dropout = dropout

    def embed(self, x, edge_index):
        h = x
        for conv, norm in zip(self.convs, self.norms):
            h = conv(h, edge_index)
            h = norm(h)
            h = F.relu(h)
            h = F.dropout(h, p=self.dropout, training=self.training)
        return h

    def forward(self, x, edge_index):
        h = self.embed(x, edge_index)
        return self.head(h)               # logits (N, 2)


class GraphAutoEncoder(nn.Module):
    """Head B — encoder/decoder; per-node reconstruction error = anomaly score."""

    def __init__(self, in_dim: int, hidden_dim: int = 128, embed_dim: int = 64,
                 dropout: float = 0.2):
        super().__init__()
        self.enc1 = SAGEConv(in_dim, hidden_dim)
        self.enc2 = SAGEConv(hidden_dim, embed_dim)
        self.dec = nn.Sequential(
            nn.Linear(embed_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, in_dim),
        )
        self.dropout = dropout

    def encode(self, x, edge_index):
        h = F.relu(self.enc1(x, edge_index))
        h = F.dropout(h, p=self.dropout, training=self.training)
        z = self.enc2(h, edge_index)
        return z

    def forward(self, x, edge_index):
        z = self.encode(x, edge_index)
        x_hat = self.dec(z)
        return x_hat, z

    @staticmethod
    def recon_error(x, x_hat) -> torch.Tensor:
        return ((x - x_hat) ** 2).mean(dim=1)     # (N,)


def focal_loss(logits, target, gamma: float = 2.0, alpha: float | None = None,
               weight: torch.Tensor | None = None) -> torch.Tensor:
    """Multi-class focal loss — down-weights the easy licit majority."""
    logp = F.log_softmax(logits, dim=1)
    p = logp.exp()
    ce = F.nll_loss(logp, target, weight=weight, reduction="none")
    pt = p.gather(1, target.unsqueeze(1)).squeeze(1).clamp(1e-6, 1.0)
    loss = ((1 - pt) ** gamma) * ce
    return loss.mean()
