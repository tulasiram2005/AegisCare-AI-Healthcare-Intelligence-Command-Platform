"""
Medical text chunking — semantically aware segmentation for healthcare documents.
Chunks are typed (capability, equipment, procedure, staffing) for metadata filtering.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from app.core.logging import get_logger

logger = get_logger(__name__)

# ── Chunk type patterns ───────────────────────────────────────────────────

CHUNK_TYPE_PATTERNS: dict[str, list[str]] = {
    "capability": [
        r"\b(ICU|intensive care|trauma|emergency|critical care|level [I-V]+)\b",
        r"\b(NICU|burn unit|stroke|cardiac|surgical suite)\b",
        r"\b(inpatient|outpatient|referral|accredited|certified)\b",
    ],
    "equipment": [
        r"\b(MRI|CT|X-ray|ultrasound|ventilator|defibrillator)\b",
        r"\b(oxygen|generator|laboratory|lab|analyzer|scanner)\b",
        r"\b(dialysis|endoscope|anesthesia machine|autoclave)\b",
    ],
    "procedure": [
        r"\b(surgery|operation|procedure|cesarean|C-section|appendectomy)\b",
        r"\b(hemodialysis|transfusion|biopsy|endoscopy|laparoscopy)\b",
        r"\b(performs?|conducts?|provides?|offers?)\s+\w+",
    ],
    "staffing": [
        r"\b(doctor|physician|surgeon|specialist|nurse|midwife|anesthesiologist)\b",
        r"\b(staff|personnel|medical officer|consultant|resident)\b",
        r"\b(\d+\s+(doctors?|physicians?|nurses?|specialists?))\b",
    ],
    "infrastructure": [
        r"\b(power|electricity|water|generator|backup|facility|building)\b",
        r"\b(beds?|ward|unit|floor|wing|department)\b",
        r"\b(capacity|square meters?|sqm|renovation|construction)\b",
    ],
}


@dataclass
class Chunk:
    text: str
    chunk_index: int
    chunk_type: str
    facility_id: Optional[str] = None
    facility_name: Optional[str] = None
    region: Optional[str] = None
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "chunk_index": self.chunk_index,
            "chunk_type": self.chunk_type,
            "facility_id": self.facility_id,
            "facility_name": self.facility_name,
            "region": self.region,
            **self.metadata,
        }


def classify_chunk(text: str) -> str:
    """Classify a text chunk into a medical domain type."""
    scores: dict[str, int] = {k: 0 for k in CHUNK_TYPE_PATTERNS}
    text_lower = text.lower()

    for chunk_type, patterns in CHUNK_TYPE_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, text, re.IGNORECASE):
                scores[chunk_type] += 1

    best = max(scores, key=lambda k: scores[k])
    return best if scores[best] > 0 else "general"


def chunk_medical_text(
    text: str,
    facility_id: Optional[str] = None,
    facility_name: Optional[str] = None,
    region: Optional[str] = None,
    max_chunk_size: int = 512,
    overlap: int = 64,
) -> list[Chunk]:
    """
    Semantically chunk medical facility text.

    Strategy:
    1. Split on sentence boundaries
    2. Group into chunks respecting max_chunk_size
    3. Add overlap between adjacent chunks for context continuity
    4. Classify each chunk by medical domain type
    """
    if not text or not text.strip():
        return []

    # Sentence split — handles medical abbreviations somewhat
    sentence_pattern = re.compile(r"(?<!\w\.\w.)(?<![A-Z][a-z]\.)(?<=\.|\?|!)\s+")
    sentences = sentence_pattern.split(text.strip())
    sentences = [s.strip() for s in sentences if s.strip()]

    chunks: list[Chunk] = []
    current_chunk: list[str] = []
    current_len = 0

    for sentence in sentences:
        sentence_len = len(sentence)

        if current_len + sentence_len > max_chunk_size and current_chunk:
            # Finalize current chunk
            chunk_text = " ".join(current_chunk)
            chunks.append(Chunk(
                text=chunk_text,
                chunk_index=len(chunks),
                chunk_type=classify_chunk(chunk_text),
                facility_id=facility_id,
                facility_name=facility_name,
                region=region,
            ))
            # Overlap: keep last sentence(s) for context
            overlap_words = " ".join(current_chunk).split()[-overlap:]
            current_chunk = [" ".join(overlap_words)] if overlap_words else []
            current_len = len(" ".join(current_chunk))

        current_chunk.append(sentence)
        current_len += sentence_len + 1

    # Final chunk
    if current_chunk:
        chunk_text = " ".join(current_chunk)
        if chunk_text.strip():
            chunks.append(Chunk(
                text=chunk_text,
                chunk_index=len(chunks),
                chunk_type=classify_chunk(chunk_text),
                facility_id=facility_id,
                facility_name=facility_name,
                region=region,
            ))

    logger.debug(
        "Chunked medical text",
        facility=facility_name,
        chunk_count=len(chunks),
        types=list({c.chunk_type for c in chunks}),
    )
    return chunks
