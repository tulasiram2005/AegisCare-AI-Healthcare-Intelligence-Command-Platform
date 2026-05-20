"""
Celery tasks for bulk facility ingestion.
Used when importing the Ghana VF dataset (CSV/JSON → DB → vector store).
"""
from __future__ import annotations

import asyncio
import json
from typing import Any

from app.core.celery_app import celery_app
from app.core.logging import get_logger
from app.services.rag.chunker import chunk_medical_text
from app.services.rag.vector_store import get_vector_store

logger = get_logger(__name__)


@celery_app.task(bind=True, name="app.tasks.ingestion.ingest_facility_text", max_retries=3)
def ingest_facility_text(self, facility_data: dict[str, Any]) -> dict:
    """
    Celery task: chunk and index a single facility's text data.
    Called during bulk dataset import.
    """
    try:
        raw_text = facility_data.get("raw_text", "")
        if not raw_text.strip():
            return {"status": "skipped", "reason": "empty text"}

        chunks = chunk_medical_text(
            text=raw_text,
            facility_id=facility_data.get("id"),
            facility_name=facility_data.get("name"),
            region=facility_data.get("region"),
        )

        vs = get_vector_store()
        chunk_ids = vs.add_chunks(chunks)

        logger.info(
            "Ingested facility",
            facility=facility_data.get("name"),
            chunks=len(chunk_ids),
        )
        return {"status": "ok", "chunk_ids": chunk_ids, "count": len(chunk_ids)}

    except Exception as exc:
        logger.error("Ingestion task failed", error=str(exc))
        raise self.retry(exc=exc, countdown=5)
