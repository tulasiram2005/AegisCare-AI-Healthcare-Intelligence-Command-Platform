"""
Document Parsing Agent — Phase 1 of the IDP pipeline.

Extracts structured medical intelligence from free-form facility text:
- Medical specialties (matched to VF ontology)
- Clinical procedures
- Equipment and technology
- Capabilities and care levels
- Staffing indicators
- Infrastructure observations
"""
from __future__ import annotations

import json
import time
from typing import Any

from app.agents.base import BaseAgent
from app.agents.state import AgentState, ExtractedEntities, ReasoningStep
from app.core.logging import get_logger
from app.services.rag.vector_store import get_vector_store

logger = get_logger(__name__)

SYSTEM_PROMPT = """You are a medical intelligence extraction specialist working for the Virtue Foundation.
Your task is to extract structured medical data from unstructured healthcare facility descriptions.

SPECIALTY ONTOLOGY (use exact values):
internalMedicine, familyMedicine, pediatrics, cardiology, generalSurgery,
emergencyMedicine, gynecologyAndObstetrics, orthopedicSurgery, dentistry,
ophthalmology, psychiatry, neurology, radiology, anesthesiology, pathology,
urology, dermatology, oncology, nephrology, pulmonology

EXTRACTION RULES:
- Only extract specialties EXPLICITLY stated or STRONGLY implied by specific clinical activities
- Do NOT infer specialties from vague statements
- For staffing: extract exact counts when stated ("4 medical officers" → 4)
- For equipment: include specific models/brands when mentioned
- For capabilities: include care levels, accreditations, special units (ICU, NICU, burn unit)
- Mark any claim that seems inconsistent or suspicious with [SUSPICIOUS] prefix

Return ONLY valid JSON matching this schema exactly:
{
  "specialties": ["list of specialty strings from ontology only"],
  "procedures": ["declarative statements: 'Performs X', 'Offers Y 3x weekly'"],
  "equipment": ["declarative statements: 'Has X', 'Operates Y model Z'"],
  "capabilities": ["declarative: 'Level II trauma', 'ICU with 12 beds', 'NICU'"],
  "staffing_notes": ["'Has N doctors', 'Visiting surgeon monthly'"],
  "infrastructure_notes": ["'Unreliable power', 'Generator backup theater only'"],
  "extraction_confidence": 0.0 to 1.0,
  "suspicious_claims": ["list of suspicious claims found"]
}"""


class DocumentParserAgent(BaseAgent):
    name = "document_parser"

    def run(self, state: AgentState) -> dict:
        raw_text = state["raw_text"]
        facility_name = state.get("facility_name", "Unknown Facility")
        region = state.get("region", "Unknown Region")

        logger.info("DocumentParser: starting extraction", facility=facility_name)
        start_ms = int(time.monotonic() * 1000)

        # ── RAG context retrieval ───────────────────────────────────────
        vector_store = get_vector_store()
        retrieved = vector_store.search(
            query=raw_text[:500],  # Use first 500 chars as query
            top_k=3,
            similarity_threshold=0.6,
        )
        context_snippets = [r.text for r in retrieved]
        citations_from_rag = [r.to_citation() for r in retrieved]

        # ── Build user message ──────────────────────────────────────────
        context_str = "\n\n".join(context_snippets) if context_snippets else "No similar facilities found."
        user_message = f"""Facility: {facility_name}
Region: {region}

--- FACILITY TEXT TO EXTRACT ---
{raw_text}

--- SIMILAR FACILITY CONTEXT (for reference, do not copy directly) ---
{context_str}

Extract all medical intelligence from the facility text above. Be precise and conservative."""

        # ── LLM call ────────────────────────────────────────────────────
        try:
            response_text = self._call_llm_with_retry(
                system_prompt=SYSTEM_PROMPT,
                user_message=user_message,
                temperature=0.05,  # Very low — deterministic extraction
            )

            # Parse JSON response
            # Strip any markdown code fences if present
            clean = response_text.strip()
            if clean.startswith("```"):
                clean = clean.split("```")[1]
                if clean.startswith("json"):
                    clean = clean[4:]
            extracted = json.loads(clean.strip())

        except json.JSONDecodeError as e:
            logger.error("Failed to parse LLM JSON response", error=str(e))
            return {
                **state,
                "processing_errors": state.get("processing_errors", []) + [f"DocumentParser JSON parse error: {str(e)}"],
            }
        except Exception as e:
            logger.error("DocumentParser LLM call failed", error=str(e))
            return {
                **state,
                "processing_errors": state.get("processing_errors", []) + [f"DocumentParser: {str(e)}"],
            }

        elapsed_ms = int(time.monotonic() * 1000) - start_ms

        entities: ExtractedEntities = {
            "specialties": extracted.get("specialties", []),
            "procedures": extracted.get("procedures", []),
            "equipment": extracted.get("equipment", []),
            "capabilities": extracted.get("capabilities", []),
            "staffing_notes": extracted.get("staffing_notes", []),
            "infrastructure_notes": extracted.get("infrastructure_notes", []),
        }

        suspicious = extracted.get("suspicious_claims", [])
        confidence = float(extracted.get("extraction_confidence", 0.7))

        step: ReasoningStep = {
            "step": len(state.get("reasoning_steps", [])) + 1,
            "agent": self.name,
            "action": "extract_medical_entities",
            "input_summary": f"Parsed {len(raw_text)} chars from {facility_name}",
            "output_summary": (
                f"Extracted {len(entities['specialties'])} specialties, "
                f"{len(entities['procedures'])} procedures, "
                f"{len(entities['equipment'])} equipment items, "
                f"{len(entities['capabilities'])} capabilities. "
                f"Flagged {len(suspicious)} suspicious claims."
            ),
            "citations": citations_from_rag,
            "confidence": confidence,
            "timestamp_ms": elapsed_ms,
        }

        logger.info(
            "DocumentParser: extraction complete",
            facility=facility_name,
            specialties=entities["specialties"],
            suspicious_count=len(suspicious),
            confidence=confidence,
            elapsed_ms=elapsed_ms,
        )

        return {
            **state,
            "extracted_entities": entities,
            "retrieved_context": [r.to_citation() for r in retrieved],
            "reasoning_steps": [step],
            "all_citations": citations_from_rag,
            "final_confidence": confidence,
        }
