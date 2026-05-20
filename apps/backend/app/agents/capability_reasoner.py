"""
Capability Reasoning Agent — Phase 3 of the IDP pipeline.

Infers the TRUE healthcare capability level of a facility,
accounting for infrastructure gaps and staffing limitations.

Key logic:
- ICU claimed but no oxygen + no anesthesiologist → downgrade to "observation ward"
- Trauma 24/7 claimed but visiting surgeon only → downgrade to "stabilization only"
- C-section claimed but no theater/anesthesia → flag as unverified
"""
from __future__ import annotations

import json
import time

from app.agents.base import BaseAgent
from app.agents.state import AgentState, CapabilityAssessment, ReasoningStep
from app.core.logging import get_logger

logger = get_logger(__name__)

SYSTEM_PROMPT = """You are a senior medical capability assessor for the Virtue Foundation NGO.

Your task: Given extracted medical data AND validation findings, determine the ACTUAL healthcare capability
of this facility — not what it claims, but what it can realistically deliver.

CARE LEVEL DEFINITIONS:
- basic: Primary care, outpatient, basic emergency stabilization only
- secondary: Inpatient care, general surgery, obstetrics, limited specialties
- tertiary: Full ICU, multiple specialties, complex surgery, 24/7 emergency
- specialized: Teaching hospital level, sub-specialties, research capability

DOWNGRADE RULES (apply in order):
1. If ICU is claimed but oxygen infrastructure is absent → capability = observation_ward
2. If trauma surgery is claimed but no resident surgeon → capability = stabilization_referral_only
3. If 24/7 emergency is claimed but <2 medical officers → capability = daytime_emergency_only
4. If NICU is claimed but no neonatologist and no monitoring equipment → remove NICU from verified
5. Apply any other contradictions from validation findings

REASONING CHAIN: Explicitly state EACH downgrade you apply and WHY.

Return ONLY valid JSON:
{
  "verified_capabilities": ["capabilities that are confirmed by evidence"],
  "downgraded_capabilities": [
    {
      "original_claim": "what was claimed",
      "actual_capability": "what is realistic",
      "reason": "specific infrastructure/staffing gap",
      "downgrade_rule": "which rule was applied"
    }
  ],
  "unsupported_claims": ["claims with zero supporting evidence"],
  "true_care_level": "basic|secondary|tertiary|specialized",
  "care_level_rationale": "1-2 sentence explanation",
  "recommended_referral_for": ["list of conditions this facility CANNOT handle"],
  "reasoning_confidence": 0.0-1.0
}"""


class CapabilityReasonerAgent(BaseAgent):
    name = "capability_reasoner"

    def run(self, state: AgentState) -> dict:
        entities = state.get("extracted_entities")
        validation = state.get("validation_result")
        facility_name = state.get("facility_name", "Unknown")

        if not entities:
            return state

        logger.info("CapabilityReasoner: inferring true capability", facility=facility_name)
        start_ms = int(time.monotonic() * 1000)

        user_message = f"""Facility: {facility_name}
Region: {state.get('region', 'Unknown')}

EXTRACTED ENTITIES:
Capabilities claimed: {json.dumps(entities.get('capabilities', []))}
Specialties: {json.dumps(entities.get('specialties', []))}
Equipment: {json.dumps(entities.get('equipment', []))}
Staffing: {json.dumps(entities.get('staffing_notes', []))}
Infrastructure: {json.dumps(entities.get('infrastructure_notes', []))}

VALIDATION FINDINGS:
Flags: {json.dumps(validation.get('flags', []) if validation else [])}
Contradictions: {json.dumps(validation.get('contradictions', []) if validation else [])}
Anomaly risk: {validation.get('anomaly_risk_score', 0) if validation else 0}

Apply all downgrade rules systematically. Show your reasoning chain."""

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
            assessed = json.loads(clean.strip())

        except (json.JSONDecodeError, Exception) as e:
            logger.error("CapabilityReasoner failed", error=str(e))
            return {
                **state,
                "processing_errors": state.get("processing_errors", []) + [f"CapabilityReasoner: {str(e)}"],
            }

        elapsed_ms = int(time.monotonic() * 1000) - start_ms

        # Build downgraded list as flat strings for the state
        downgraded_flat = [
            f"{d['original_claim']} → {d['actual_capability']} (reason: {d['reason']})"
            for d in assessed.get("downgraded_capabilities", [])
            if isinstance(d, dict)
        ]

        assessment: CapabilityAssessment = {
            "verified_capabilities": assessed.get("verified_capabilities", []),
            "downgraded_capabilities": downgraded_flat,
            "unsupported_claims": assessed.get("unsupported_claims", []),
            "true_care_level": assessed.get("true_care_level", "basic"),
        }

        conf = float(assessed.get("reasoning_confidence", 0.7))
        step: ReasoningStep = {
            "step": len(state.get("reasoning_steps", [])) + 1,
            "agent": self.name,
            "action": "infer_true_capability",
            "input_summary": f"Reasoning over {len(entities.get('capabilities', []))} capability claims",
            "output_summary": (
                f"True care level: {assessment['true_care_level']}. "
                f"{len(downgraded_flat)} claims downgraded. "
                f"{len(assessment['unsupported_claims'])} unsupported. "
                f"{assessed.get('care_level_rationale', '')}"
            ),
            "citations": [],
            "confidence": conf,
            "timestamp_ms": elapsed_ms,
        }

        logger.info(
            "CapabilityReasoner: complete",
            facility=facility_name,
            true_level=assessment["true_care_level"],
            downgrades=len(downgraded_flat),
            elapsed_ms=elapsed_ms,
        )

        return {
            **state,
            "capability_assessment": assessment,
            "reasoning_steps": [step],
            "final_confidence": min(state.get("final_confidence", conf), conf),
        }
