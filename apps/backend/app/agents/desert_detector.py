"""
Medical Desert Detection Agent — Phase 4.

Analyzes healthcare coverage gaps for a region:
- Emergency care access
- Specialty availability
- Infrastructure reliability
- Geographic accessibility
- Referral pathway viability

Outputs a 0-10 desert index (higher = worse access).
"""
from __future__ import annotations

import json
import time

from app.agents.base import BaseAgent
from app.agents.state import AgentState, DesertAnalysis, ReasoningStep
from app.core.logging import get_logger
from app.services.rag.vector_store import get_vector_store

logger = get_logger(__name__)

SYSTEM_PROMPT = """You are a healthcare geography analyst specializing in medical desert detection for sub-Saharan Africa.

A "medical desert" is a region where the population lacks adequate access to essential healthcare services.

DESERT INDEX SCORING (0-10, higher = worse access):
- Emergency readiness (0-10): 10 = no emergency care within 60km; 0 = 24/7 ER nearby
- Specialty coverage (0-10): 10 = no specialists; 0 = full specialty coverage
- Infrastructure quality (0-10): 10 = unreliable power/water/equipment; 0 = fully equipped
- Geographic accessibility (0-10): 10 = >120km to referral; 0 = referral within 20km
- Overall index = weighted average: emergency(0.35) + specialty(0.25) + infrastructure(0.25) + geography(0.15)

CRITICAL SPECIALTIES FOR LOW-INCOME SETTINGS:
- emergencyMedicine, gynecologyAndObstetrics, pediatrics, generalSurgery, anesthesiology

Score higher if ANY critical specialty is completely absent.

Return ONLY valid JSON:
{
  "desert_index": 0.0-10.0,
  "emergency_readiness": 0.0-10.0,
  "specialty_coverage": 0.0-10.0,
  "infrastructure_score": 0.0-10.0,
  "geographic_accessibility": 0.0-10.0,
  "specialty_gaps": ["missing specialties that are critical"],
  "infrastructure_gaps": ["specific infrastructure deficiencies"],
  "nearest_referral_estimate_km": number or null,
  "recommendations": [
    "specific, actionable recommendation for NGO intervention"
  ],
  "priority_level": "critical|high|medium|low",
  "reasoning": "2-3 sentence explanation of the overall desert assessment"
}"""


class DesertDetectorAgent(BaseAgent):
    name = "desert_detector"

    def run(self, state: AgentState) -> dict:
        entities = state.get("extracted_entities")
        capability = state.get("capability_assessment")
        validation = state.get("validation_result")
        facility_name = state.get("facility_name", "Unknown")
        region = state.get("region", "Unknown Region")

        logger.info("DesertDetector: analyzing region", facility=facility_name, region=region)
        start_ms = int(time.monotonic() * 1000)

        # Search for similar region context
        vector_store = get_vector_store()
        region_context = vector_store.search(
            query=f"healthcare access {region} emergency specialties",
            top_k=3,
            region_filter=region if region != "Unknown Region" else None,
            similarity_threshold=0.55,
        )
        region_citations = [r.to_citation() for r in region_context]

        user_message = f"""Facility: {facility_name}
Region: {region}
Country: Ghana

VERIFIED CAPABILITIES (after downgrade analysis):
{json.dumps(capability.get('verified_capabilities', []) if capability else [])}

TRUE CARE LEVEL: {capability.get('true_care_level', 'unknown') if capability else 'unknown'}

SPECIALTY GAPS IDENTIFIED:
Staffing: {json.dumps(entities.get('staffing_notes', []) if entities else [])}
Infrastructure issues: {json.dumps(entities.get('infrastructure_notes', []) if entities else [])}
Downgraded claims: {json.dumps(capability.get('downgraded_capabilities', []) if capability else [])}

VALIDATION ANOMALY RISK: {validation.get('anomaly_risk_score', 0) if validation else 0}

SIMILAR FACILITIES IN REGION (for context):
{chr(10).join([f"- {c['source_text'][:150]}" for c in region_citations]) or "No similar facilities found in database."}

Score this region's healthcare desert status. Be precise."""

        try:
            response_text = self._call_llm_with_retry(
                system_prompt=SYSTEM_PROMPT,
                user_message=user_message,
                temperature=0.1,
            )
            clean = response_text.strip()
            if clean.startswith("```"):
                clean = clean.split("```")[1]
                if clean.startswith("json"):
                    clean = clean[4:]
            desert_data = json.loads(clean.strip())

        except Exception as e:
            logger.error("DesertDetector failed", error=str(e))
            return {
                **state,
                "processing_errors": state.get("processing_errors", []) + [f"DesertDetector: {str(e)}"],
            }

        elapsed_ms = int(time.monotonic() * 1000) - start_ms

        analysis: DesertAnalysis = {
            "desert_index": float(desert_data.get("desert_index", 5.0)),
            "emergency_readiness": float(desert_data.get("emergency_readiness", 5.0)),
            "specialty_gaps": desert_data.get("specialty_gaps", []),
            "infrastructure_gaps": desert_data.get("infrastructure_gaps", []),
            "nearest_referral_km": desert_data.get("nearest_referral_estimate_km"),
            "recommendations": desert_data.get("recommendations", []),
        }

        step: ReasoningStep = {
            "step": len(state.get("reasoning_steps", [])) + 1,
            "agent": self.name,
            "action": "compute_desert_index",
            "input_summary": f"Analyzing {region} healthcare coverage",
            "output_summary": (
                f"Desert index: {analysis['desert_index']:.1f}/10 "
                f"({desert_data.get('priority_level', 'unknown')} priority). "
                f"{len(analysis['specialty_gaps'])} specialty gaps. "
                f"{desert_data.get('reasoning', '')}"
            ),
            "citations": region_citations,
            "confidence": 1.0 - (analysis["desert_index"] / 10),
            "timestamp_ms": elapsed_ms,
        }

        logger.info(
            "DesertDetector: complete",
            region=region,
            desert_index=analysis["desert_index"],
            priority=desert_data.get("priority_level"),
            elapsed_ms=elapsed_ms,
        )

        return {
            **state,
            "desert_analysis": analysis,
            "reasoning_steps": [step],
            "all_citations": region_citations,
        }
