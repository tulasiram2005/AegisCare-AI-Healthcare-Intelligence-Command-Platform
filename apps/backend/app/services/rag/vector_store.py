"""
FAISS-backed vector store with metadata filtering, hybrid retrieval,
and retrieval provenance tracking.

Architecture:
- FAISS IndexFlatIP (inner product on L2-normalized vectors = cosine similarity)
- SQLite sidecar for metadata + chunk lineage
- In-process for hackathon; swap backend to LanceDB for production scale
"""
from __future__ import annotations

import json
import os
import pickle
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import faiss
import numpy as np

from app.core.config import settings
from app.core.logging import get_logger
from app.services.rag.chunker import Chunk
from app.services.rag.embedder import get_embedding_service

logger = get_logger(__name__)


@dataclass
class RetrievalResult:
    """A single retrieved chunk with provenance metadata."""
    chunk_id: str
    text: str
    score: float               # cosine similarity
    chunk_type: str
    facility_id: Optional[str]
    facility_name: Optional[str]
    region: Optional[str]
    metadata: dict = field(default_factory=dict)

    def to_citation(self) -> dict:
        return {
            "row_id": self.chunk_id,
            "source_text": self.text[:200] + "..." if len(self.text) > 200 else self.text,
            "relevance_score": round(self.score, 4),
            "facility": self.facility_name,
            "region": self.region,
            "chunk_type": self.chunk_type,
        }


class FAISSVectorStore:
    """
    Persistent FAISS vector store.

    Persists:
    - FAISS index binary (index.faiss)
    - Chunk metadata dict (metadata.pkl)
    """

    def __init__(self, store_path: str = settings.vector_store_path):
        self.store_path = Path(store_path)
        self.store_path.mkdir(parents=True, exist_ok=True)

        self._index_path = self.store_path / "index.faiss"
        self._meta_path = self.store_path / "metadata.pkl"

        self._embedder = get_embedding_service()
        self._dimension = self._embedder.dimension

        self._index: faiss.IndexFlatIP
        self._metadata: dict[int, dict]  # faiss_idx → chunk metadata

        self._load_or_create()

    def _load_or_create(self) -> None:
        if self._index_path.exists() and self._meta_path.exists():
            logger.info("Loading existing FAISS index", path=str(self._index_path))
            self._index = faiss.read_index(str(self._index_path))
            with open(self._meta_path, "rb") as f:
                self._metadata = pickle.load(f)
            logger.info("FAISS index loaded", vectors=self._index.ntotal)
        else:
            logger.info("Creating new FAISS index", dimension=self._dimension)
            self._index = faiss.IndexFlatIP(self._dimension)
            self._metadata = {}

    def _save(self) -> None:
        faiss.write_index(self._index, str(self._index_path))
        with open(self._meta_path, "wb") as f:
            pickle.dump(self._metadata, f)

    def add_chunks(self, chunks: list[Chunk]) -> list[str]:
        """
        Embed and add chunks to the index.
        Returns list of assigned chunk IDs.
        """
        if not chunks:
            return []

        texts = [c.text for c in chunks]
        embeddings = self._embedder.embed(texts)  # (N, D) float32

        chunk_ids: list[str] = []
        start_idx = self._index.ntotal

        for i, chunk in enumerate(chunks):
            faiss_idx = start_idx + i
            chunk_id = str(uuid.uuid4())
            self._metadata[faiss_idx] = {
                "chunk_id": chunk_id,
                "text": chunk.text,
                "chunk_type": chunk.chunk_type,
                "chunk_index": chunk.chunk_index,
                "facility_id": chunk.facility_id,
                "facility_name": chunk.facility_name,
                "region": chunk.region,
                **chunk.metadata,
            }
            chunk_ids.append(chunk_id)

        self._index.add(embeddings)
        self._save()

        logger.info(
            "Added chunks to vector store",
            count=len(chunks),
            total=self._index.ntotal,
        )
        return chunk_ids

    def search(
        self,
        query: str,
        top_k: int = settings.rag_top_k,
        chunk_type_filter: Optional[str] = None,
        region_filter: Optional[str] = None,
        similarity_threshold: float = settings.rag_similarity_threshold,
    ) -> list[RetrievalResult]:
        """
        Hybrid semantic search with optional metadata filters.
        Returns results above similarity_threshold, sorted by score desc.
        """
        if self._index.ntotal == 0:
            logger.warning("Vector store is empty")
            return []

        query_emb = self._embedder.embed_single(query).reshape(1, -1)

        # Retrieve more candidates than needed to allow post-filtering
        k = min(top_k * 4, self._index.ntotal)
        scores, indices = self._index.search(query_emb, k)

        results: list[RetrievalResult] = []
        for score, idx in zip(scores[0], indices[0]):
            if idx == -1:  # FAISS padding
                continue
            if score < similarity_threshold:
                continue

            meta = self._metadata.get(idx, {})

            # Metadata filters
            if chunk_type_filter and meta.get("chunk_type") != chunk_type_filter:
                continue
            if region_filter and meta.get("region", "").lower() != region_filter.lower():
                continue

            results.append(RetrievalResult(
                chunk_id=meta.get("chunk_id", str(idx)),
                text=meta.get("text", ""),
                score=float(score),
                chunk_type=meta.get("chunk_type", "general"),
                facility_id=meta.get("facility_id"),
                facility_name=meta.get("facility_name"),
                region=meta.get("region"),
                metadata={k: v for k, v in meta.items()
                          if k not in {"chunk_id", "text", "chunk_type",
                                       "facility_id", "facility_name", "region"}},
            ))

            if len(results) >= top_k:
                break

        logger.debug(
            "Vector search complete",
            query_preview=query[:60],
            results=len(results),
            top_score=round(results[0].score, 4) if results else 0,
        )
        return results

    def rerank(
        self,
        query: str,
        results: list[RetrievalResult],
        top_k: int = settings.reranker_top_k,
    ) -> list[RetrievalResult]:
        """
        Simple cross-encoder reranking using embedding similarity.
        For production: replace with a cross-encoder model (e.g. ms-marco-MiniLM).
        """
        if len(results) <= top_k:
            return results

        # Re-score with query concatenated to passage (approximates cross-encoder)
        pairs = [f"Query: {query} Passage: {r.text}" for r in results]
        pair_embeddings = self._embedder.embed(pairs)
        query_emb = self._embedder.embed_single(query)

        reranked = []
        for i, result in enumerate(results):
            cross_score = float(np.dot(query_emb, pair_embeddings[i]))
            reranked.append((cross_score, result))

        reranked.sort(key=lambda x: x[0], reverse=True)
        return [r for _, r in reranked[:top_k]]

    @property
    def total_chunks(self) -> int:
        return self._index.ntotal


_vector_store: Optional[FAISSVectorStore] = None


def get_vector_store() -> FAISSVectorStore:
    global _vector_store
    if _vector_store is None:
        _vector_store = FAISSVectorStore()
    return _vector_store
