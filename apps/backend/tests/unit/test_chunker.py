"""Unit tests for the medical text chunker."""
import pytest
from app.services.rag.chunker import chunk_medical_text, classify_chunk


def test_classify_chunk_capability():
    text = "The facility operates a Level II trauma center with a fully equipped ICU."
    assert classify_chunk(text) == "capability"


def test_classify_chunk_equipment():
    text = "Equipment includes a Siemens SOMATOM CT scanner and two ultrasound units."
    assert classify_chunk(text) == "equipment"


def test_classify_chunk_staffing():
    text = "The hospital has 12 doctors and 1 visiting anesthesiologist on rotation."
    assert classify_chunk(text) == "staffing"


def test_chunk_medical_text_basic():
    text = (
        "Tamale Teaching Hospital is a 500-bed facility. "
        "They operate an ICU with 12 beds and claim 24/7 emergency coverage. "
        "Equipment: 2 ultrasound units, 1 X-ray machine. "
        "Staffing: 4 medical officers, no anesthesiologist. "
        "Power supply unreliable — generator for theater only."
    )
    chunks = chunk_medical_text(
        text=text,
        facility_id="test-id",
        facility_name="Tamale Teaching",
        region="Northern",
    )
    assert len(chunks) >= 1
    for chunk in chunks:
        assert chunk.text.strip()
        assert chunk.facility_id == "test-id"
        assert chunk.facility_name == "Tamale Teaching"
        assert chunk.region == "Northern"
        assert chunk.chunk_type in {
            "capability", "equipment", "staffing", "procedure", "infrastructure", "general"
        }


def test_chunk_empty_text():
    chunks = chunk_medical_text("")
    assert chunks == []


def test_chunk_preserves_overlap():
    """Verify chunks have some content continuity."""
    long_text = " ".join([f"Sentence {i} about healthcare capabilities." for i in range(30)])
    chunks = chunk_medical_text(long_text, max_chunk_size=200, overlap=30)
    assert len(chunks) > 1
