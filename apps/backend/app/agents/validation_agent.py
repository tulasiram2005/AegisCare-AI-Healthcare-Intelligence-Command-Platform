"""
Validation Agent — Phase 2 of the IDP pipeline.

Detects:
- Contradictory capability claims (ICU without oxygen/anesthesia)
- Impossible staffing configurations
- Infrastructure inconsistencies
- Low-confidence extractions
- Suspicious over-reporting patterns

Assigns confidence scores and anomaly risk scores.
"""
from __future__ import annotations

import json
import time
from typing import Any

from app.agents.base import BaseAgent
from app.agents.state import AgentState, ReasoningStep, ValidationResult
from app.core.logging import get_logger

logger = get_logger(__name__)

SYSTEM_PROMPT = """You are a healthcare facility validation expert for the Virtue Foundation.

Your task: Cross-check extracted medical data for internal consistency and flag anomalies.

KNOWN INFRASTRUCTURE DEPENDENCIES (use these rules):
1. ICU capability REQUIRES: reliable power supply, oxygen infrastructure, at minimum 1 anesthesiologist or intensivist
2. Trauma surgery REQUIRES: operating theater, blood bank or cross-match capability, surgeon available >50% time
3. NICU REQUIRES: incubators, oxygen saturation monitoring, neonatologist or trained pediatrician
4. Emergency medicine 24/7 REQUIRES: at least 2 medical officers on call, power backup
5. Obstetric surgery (C-section) REQUIRES: operating theater, anesthesia capability
6. Hemodialysis REQUIRES: water purification, reliable electricity, trained staff

ANOMALY TYPES:
- capability_without_infrastructure: Claims capability but lacks required infrastructure
- staffing_impossible: Staffing numbers inconsistent with claimed services
- equipment_mismatch: Claims procedures requiring equipment not listed
- over_reporting: Multiple implausible claims together suggest data quality issues
- incomplete_data: Critical fields missing for claimed care level

Return ONLY valid JSON:
{
  "flags": ["list of specific anomaly descriptions"],
  "anomaly_types": ["capability_without_infrastructure", etc.],
  "contradictions": [
    {
      "claim": "what was claimed",
      "conflict": "what contradicts it",
      "rule": "which dependency rule is violated",
      "severity": "critical|high|medium|low"
    }
  ],
  "confidence_score": 0.0-1.0,
  "anomaly_risk_score": 0.0-1.0,
  "validation_notes": "brief overall assessment"
}"""


class ValidationAgent(BaseAgent):
    name = "validation_agent"

    def run(self, state: AgentState) -> dict:
        entities = state.get("extracted_entities")
        if not entities:
            return {**state, "processing_errors": state.get("processing_errors", []) + ["ValidationAgent: no entities to validate"]}

        facility_name = state.get("facility_name", "Unknown")
        logger.info("ValidationAgent: starting validation", facility=facility_name)
        start_ms = int(time.monotonic() * 1000)

        # Build validation context
        user_message = f"""Facility: {facility_name}
Region: {state.get('region', 'Unknown')}

EXTRACTED DATA TO VALIDATE:

Specialties: {json.dumps(entities.get('specialties', []))}
Procedures: {json.dumps(entities.get('procedures', []))}
Equipment: {json.dumps(entities.get('equipment', []))}
Capabilities: {json.dumps(entities.get('capabilities', []))}
Staffing: {json.dumps(entities.get('staffing_notes', []))}
Infrastructure: {json.dumps(entities.get('infrastructure_notes', []))}

Original text excerpt: {state['raw_text'][:600]}

Check every capability claim against the infrastructure dependency rules.
Be thorough — missed anomalies cost lives."""

        try:
            response_text = self._call_llm_with_retry(
                system_prompt=SYSTEM_PROMPT,
                user_message=user_message,
                temperature=0.05,
            )

            clean = response_text.strip()
            if clean.startswith("```"):
                clean = clean.split("```")[1]
                if clean.startswith("json"):
                    clean = clean[4:]
            validated = json.loads(clean.strip())

        except json.JSONDecodeError:
            logger.error("ValidationAgent returned invalid JSON")
            return {
                **state,
                "processing_errors": state.get("processing_errors", []) + ["ValidationAgent: invalid JSON response"],
            }
        except Exception as e:
            logger.error("ValidationAgent failed", error=str(e))
            return {**state, "processing_errors": state.get("processing_errors", []) + [f"ValidationAgent: {str(e)}"]}

        elapsed_ms = int(time.monotonic() * 1000) - start_ms

        result: ValidationResult = {
            "flags": validated.get("flags", []),
            "confidence_score": float(validated.get("confidence_score", 0.7)),
            "anomaly_risk_score": float(validated.get("anomaly_risk_score", 0.0)),
            "contradictions": validated.get("contradictions", []),
        }

        flags = result["flags"]
        contradictions = result["contradictions"]
        conf = result["confidence_score"]
        risk = result["anomaly_risk_score"]

        step: ReasoningStep = {
            "step": len(state.get("reasoning_steps", [])) + 1,
            "agent": self.name,
            "action": "validate_capability_claims",
            "input_summary": f"Validating {sum(len(v) for v in entities.values() if isinstance(v, list))} extracted items",
            "output_summary": (
                f"Found {len(flags)} validation flags, {len(contradictions)} contradictions. "
                f"Confidence: {conf:.2f}, Anomaly risk: {risk:.2f}. "
                f"{validated.get('validation_notes', '')}"
            ),
            "citations": [],
            "confidence": conf,
            "timestamp_ms": elapsed_ms,
        }

        logger.info(
            "ValidationAgent: complete",
            facility=facility_name,
            flags=len(flags),
            contradictions=len(contradictions),
            risk=risk,
            elapsed_ms=elapsed_ms,
        )

        return {
            **state,
            "validation_result": result,
            "reasoning_steps": [step],
            "final_confidence": conf,
            "final_anomaly_risk": risk,
        }
