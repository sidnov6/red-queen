"""Embedding abstraction.

Prefers a local sentence-transformer (all-MiniLM-L6-v2). If the model can't be
loaded (offline / first-run download blocked), falls back to a deterministic
hashed character-n-gram embedding so the system NEVER hard-fails — RAG and
novelty search keep working, just with coarser semantics. The dimensionality is
fixed either way so downstream code is agnostic.
"""
from __future__ import annotations

import hashlib

import numpy as np

_FALLBACK_DIM = 384      # match MiniLM so vectors are interchangeable


class Embedder:
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self.model_name = model_name
        self._model = None
        self._mode = "fallback"
        try:
            from sentence_transformers import SentenceTransformer

            # Pin to CPU: MiniLM is tiny and MPS first-encode kernel compilation
            # costs ~80s + ~2s/call, which would dominate the loop. On CPU each
            # short-text encode is sub-millisecond.
            self._model = SentenceTransformer(model_name, device="cpu")
            self._mode = "sentence-transformers"
            getdim = getattr(self._model, "get_embedding_dimension", None) or \
                self._model.get_sentence_embedding_dimension
            self.dim = getdim()
        except Exception:
            self.dim = _FALLBACK_DIM

    @property
    def mode(self) -> str:
        return self._mode

    def encode(self, texts: list[str] | str) -> np.ndarray:
        single = isinstance(texts, str)
        if single:
            texts = [texts]
        if self._model is not None:
            vecs = self._model.encode(texts, normalize_embeddings=True,
                                      show_progress_bar=False)
            vecs = np.asarray(vecs, dtype=np.float32)
        else:
            vecs = np.stack([self._hash_embed(t) for t in texts]).astype(np.float32)
        return vecs[0] if single else vecs

    def _hash_embed(self, text: str) -> np.ndarray:
        """Deterministic char-trigram hashing into a fixed vector, L2-normalised."""
        vec = np.zeros(_FALLBACK_DIM, dtype=np.float32)
        t = f"  {text.lower()} "
        for i in range(len(t) - 2):
            tri = t[i:i + 3]
            h = int(hashlib.md5(tri.encode()).hexdigest(), 16)
            vec[h % _FALLBACK_DIM] += 1.0
        norm = np.linalg.norm(vec)
        return vec / norm if norm > 0 else vec


_SHARED: Embedder | None = None


def get_embedder(model_name: str = "all-MiniLM-L6-v2") -> Embedder:
    global _SHARED
    if _SHARED is None:
        _SHARED = Embedder(model_name)
    return _SHARED


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na == 0 or nb == 0:
        return 0.0
    return float(np.dot(a, b) / (na * nb))
