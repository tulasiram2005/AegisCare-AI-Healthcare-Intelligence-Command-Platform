"""
Embedding service using sentence-transformers.
Handles batching, caching, and model lifecycle.
"""
from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from typing import Optional

import numpy as np
from sentence_transformers import SentenceTransformer

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class EmbeddingService:
    """Singleton embedding service. Model loaded once on first use."""

    def __init__(self, model_name: str = settings.embedding_model):
        self._model_name = model_name
        self._model: Optional[SentenceTransformer] = None

    def _load_model(self) -> SentenceTransformer:
        if self._model is None:
            logger.info("Loading embedding model", model=self._model_name)
            self._model = SentenceTransformer(self._model_name)
            logger.info("Embedding model loaded", dimension=self._model.get_sentence_embedding_dimension())
        return self._model

    def embed(self, texts: list[str], batch_size: int = 32) -> np.ndarray:
        """
        Embed a list of texts. Returns (N, D) float32 array.
        Handles batching internally.
        """
        if not texts:
            return np.array([], dtype=np.float32)

        model = self._load_model()
        logger.debug("Embedding texts", count=len(texts))

        embeddings = model.encode(
            texts,
            batch_size=batch_size,
            show_progress_bar=False,
            normalize_embeddings=True,  # L2-normalized for cosine similarity
            convert_to_numpy=True,
        )
        return embeddings.astype(np.float32)

    def embed_single(self, text: str) -> np.ndarray:
        return self.embed([text])[0]

    def cache_key(self, text: str) -> str:
        return hashlib.sha256(f"{self._model_name}:{text}".encode()).hexdigest()[:16]

    @property
    def dimension(self) -> int:
        return self._load_model().get_sentence_embedding_dimension()


@lru_cache(maxsize=1)
def get_embedding_service() -> EmbeddingService:
    return EmbeddingService()
