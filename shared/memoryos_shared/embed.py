"""Embedding backends shared by the indexing worker and the app server.

``MEMORYOS_EMBEDDER`` selects the backend:
  - ``sentence-transformers`` (default): ``paraphrase-multilingual-MiniLM-L12-v2``
  - ``ollama``: local Ollama server (e.g. ``nomic-embed-text``)
  - ``dummy``: deterministic hash-based vectors for offline development

The heavy sentence-transformers import is deferred until the backend is chosen,
so the server can boot without torch installed if a lighter backend is selected.
"""

import hashlib
import os
from pathlib import Path
from typing import Protocol

import numpy as np

from .locations import Locations, current

DEFAULT_MODEL = os.environ.get(
    "MEMORYOS_EMBED_MODEL",
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
)
DEFAULT_DIM = int(os.environ.get("MEMORYOS_EMBED_DIM", "384"))


class Embedder(Protocol):
    dim: int

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class SentenceTransformersEmbedder:
    def __init__(
        self,
        model_name: str = DEFAULT_MODEL,
        cache_folder: Path | str | None = None,
    ):
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(model_name, cache_folder=cache_folder)
        self.dim = self.model.get_sentence_embedding_dimension()

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = self.model.encode(texts, normalize_embeddings=True)
        return [list(map(float, v)) for v in vectors]


class OllamaEmbedder:
    def __init__(self, model: str = "nomic-embed-text", url: str | None = None):
        import httpx

        self.model = model
        self.url = url or os.environ.get("MEMORYOS_OLLAMA_URL", "http://localhost:11434")
        self._httpx = httpx
        self._dim: int | None = None

    @property
    def dim(self) -> int:
        if self._dim is None:
            self._dim = len(self.embed([""])[0])
        return self._dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        resp = self._httpx.post(
            f"{self.url}/api/embed",
            json={"model": self.model, "input": texts},
            timeout=120,
        )
        resp.raise_for_status()
        return resp.json()["embeddings"]


class DummyEmbedder:
    """Deterministic pseudo-embeddings so the pipeline runs without a model."""

    def __init__(self, dim: int = DEFAULT_DIM):
        self.dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        out = []
        for text in texts:
            digest = hashlib.sha256(text.encode("utf-8")).digest()
            seed = int.from_bytes(digest[:8], "little")
            rng = np.random.default_rng(seed)
            vec = rng.standard_normal(self.dim)
            vec = vec / (np.linalg.norm(vec) + 1e-12)
            out.append(vec.tolist())
        return out


_embedder: Embedder | None = None


def get_embedder(locations: Locations | None = None) -> Embedder:
    global _embedder
    if _embedder is None:
        backend = os.environ.get("MEMORYOS_EMBEDDER", "sentence-transformers").strip().lower()
        if backend == "ollama":
            _embedder = OllamaEmbedder()
        elif backend == "dummy":
            _embedder = DummyEmbedder()
        else:
            loc = locations or current()
            _embedder = SentenceTransformersEmbedder(cache_folder=loc.model_cache)
    return _embedder