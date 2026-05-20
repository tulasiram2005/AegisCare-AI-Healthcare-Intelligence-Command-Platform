"""
Dataset ingestion script.
Reads the Ghana sample facility JSON, inserts into PostgreSQL,
chunks and indexes all raw_text into the FAISS vector store.

Usage: python scripts/ingest_dataset.py
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

# Add backend root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import configure_logging, get_logger
from app.db.database import async_session_factory, engine
from app.db.database import Base
from app.db.models import Facility
from app.services.rag.chunker import chunk_medical_text
from app.services.rag.vector_store import get_vector_store

configure_logging()
logger = get_logger("ingest")

DATASET_PATH = Path(__file__).parent.parent.parent.parent / "datasets" / "ghana_facilities_sample.json"


async def ingest_facility(session: AsyncSession, data: dict) -> Facility:
    """Insert or update a facility record."""
    external_id = data.get("external_id")

    from sqlalchemy import select
    stmt = select(Facility).where(Facility.external_id == external_id)
    result = await session.execute(stmt)
    existing = result.scalar_one_or_none()

    if existing:
        for k, v in data.items():
            if hasattr(existing, k):
                setattr(existing, k, v)
        facility = existing
        logger.info("Updated facility", name=data.get("name"))
    else:
        facility = Facility(**{k: v for k, v in data.items() if hasattr(Facility, k)})
        session.add(facility)
        logger.info("Inserted facility", name=data.get("name"))

    return facility


async def main() -> None:
    logger.info("Starting dataset ingestion", path=str(DATASET_PATH))

    if not DATASET_PATH.exists():
        logger.error("Dataset file not found", path=str(DATASET_PATH))
        sys.exit(1)

    with open(DATASET_PATH) as f:
        facilities_data = json.load(f)

    logger.info(f"Loaded {len(facilities_data)} facilities")

    vector_store = get_vector_store()
    total_chunks = 0

    async with async_session_factory() as session:
        for data in facilities_data:
            facility = await ingest_facility(session, data)
            await session.flush()  # get facility.id

            # Chunk and index raw text
            raw_text = data.get("raw_text", "")
            if raw_text:
                chunks = chunk_medical_text(
                    text=raw_text,
                    facility_id=str(facility.id),
                    facility_name=facility.name,
                    region=facility.address_region,
                )
                if chunks:
                    vector_store.add_chunks(chunks)
                    total_chunks += len(chunks)
                    logger.info(
                        "Indexed facility text",
                        facility=facility.name,
                        chunks=len(chunks),
                        types=list({c.chunk_type for c in chunks}),
                    )

        await session.commit()

    logger.info(
        "Ingestion complete",
        facilities=len(facilities_data),
        total_chunks=total_chunks,
        vector_store_total=vector_store.total_chunks,
    )


if __name__ == "__main__":
    asyncio.run(main())
