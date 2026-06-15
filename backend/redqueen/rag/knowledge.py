"""RAG Knowledge Layer (Component 8).

Indexes the seed typology corpus into an embedding space and serves two clients:
  • the adversary — retrieves real typologies in its family to ground its
    inventions in plausible structure;
  • the referee — retrieves the nearest real typology to judge realism and to
    flag reward-hacks (schemes that resemble nothing real).

Uses an in-memory cosine index (numpy) for zero-friction startup; the same
vectors are mirrored into Chroma when available for the dashboard's semantic
search. Designed to never hard-fail if Chroma or the embedding model is absent.
"""
from __future__ import annotations

import numpy as np

from .corpus import TYPOLOGY_CORPUS
from .embeddings import cosine, get_embedder


class KnowledgeBase:
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self.embedder = get_embedder(model_name)
        self.entries = list(TYPOLOGY_CORPUS)
        texts = [f"{e['title']}. {e['text']}" for e in self.entries]
        self.vectors = self.embedder.encode(texts)            # (N, dim)
        self.by_family: dict[str, list[int]] = {}
        for i, e in enumerate(self.entries):
            self.by_family.setdefault(e["family"], []).append(i)

    @property
    def embed_mode(self) -> str:
        return self.embedder.mode

    def embed(self, text: str) -> np.ndarray:
        return self.embedder.encode(text)

    def retrieve(self, query: str, k: int = 4, family: str | None = None) -> list[dict]:
        qv = self.embedder.encode(query)
        idxs = self.by_family.get(family, list(range(len(self.entries)))) if family else list(range(len(self.entries)))
        scored = [(cosine(qv, self.vectors[i]), i) for i in idxs]
        scored.sort(reverse=True)
        out = []
        for score, i in scored[:k]:
            e = dict(self.entries[i])
            e["similarity"] = round(float(score), 4)
            out.append(e)
        return out

    def nearest(self, vector: np.ndarray) -> tuple[dict, float]:
        """Nearest corpus typology to an arbitrary embedding (realism anchor)."""
        sims = [cosine(vector, v) for v in self.vectors]
        i = int(np.argmax(sims))
        return self.entries[i], float(sims[i])

    def family_examples(self, family: str, k: int = 3) -> list[dict]:
        idxs = self.by_family.get(family, [])[:k]
        return [self.entries[i] for i in idxs]
