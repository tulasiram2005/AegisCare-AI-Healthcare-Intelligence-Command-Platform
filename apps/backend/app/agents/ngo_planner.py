"""
NGO Planning Agent — answers natural language operational queries.

Generates ranked, evidence-backed recommendations for:
- Mobile unit deployment locations
- Specialist deployment priorities
- Infrastructure investment targets
- Emergency referral route improvements
"""
from __future__ import annotations

import json
import time

from app.agents.base import BaseAgent
from app.agents.state import AgentState, ReasoningStep
from app.core.logging import get_logger
from app.services.rag.vector_store import get_vector_store

logger = get_logger(__name__)

SYSTEM_PROMPT = """You are an operational planning specialist for the Virtue Foundation NGO.
You help healthcare coordinators make evidence-based decisions about resource deployment in Ghana.

RESPONSE FORMAT RULES:
- Be specific: name regions, facilities, specialties
- Rank interventions by expected impact / lives affected
- Cite the data that drives each recommendation
- Be actionable: "deploy mobile surgical unit to Northern Region corridor, Tamale-Yendi road" not "improve access"
- Consider both urgency (desert index) and feasibility (infrastructure available)

Return ONLY valid JSON:
{
  "summary": "2-3 sentence direct answer to the query",
  "recommendations": [
    {
      "rank": 1,
      "action": "specific action",
      "target_region": "region name",
      "target_facility": "facility name if applicable",
      "rationale": "why this intervention, citing specific data",
      "expected_impact": "quantified if possible",
      "priority": "critical|high|medium|low",
      "confidence": 0.0-1.0
    }
  ],
  "data_gaps": ["what additional data would improve this recommendation"],
  "caveats": ["important limitations or assumptions"]
}"""


class NGOPlannerAgent(BaseAgent):
    name = "ngo_planner"

    def run(self, state: AgentState) -> dict:
        """
        This agent is used in two modes:
        1. As part of the IDP pipeline (generates deployment insights for a single facility)
        2. Standalone via the NGO query API endpoint
        """
        query = state.get("ngo_query", "")
        facility_name = state.get("facility_name", "Unknown")
        region = state.get("region", "Unknown")
        desert = state.get("desert_analysis", {})
        capability = state.get("capability_assessment", {})

        if not query:
            # Pipeline mode: generate recommendations based on analyzed facility
            query = (
                f"Given the analysis of {facility_name} in {region}, "
                f"what NGO interventions would have the highest impact?"
            )

        logger.info("NGOPlanner: generating recommendations", query=query[:80])
        start_ms = int(time.monotonic() * 1000)

        # RAG: retrieve relevant context
        vector_store = get_vector_store()
        relevant = vector_store.search(
            query=query,
            top_k=4,
            similarity_threshold=0.55,
        )
        rag_citations = [r.to_citation() for r in relevant]
        context = "\n".join([f"- [{r.facility_name or 'Unknown'}, {r.region or 'Unknown'}]: {r.text[:200]}" for r in relevant])

        user_message = f"""QUERY: {query}

FACILITY CONTEXT:
Facility: {facility_name}
Region: {region}
True care level: {capability.get('true_care_level', 'unknown') if capability else 'unknown'}
Desert index: {desert.get('desert_index', 'unknown') if desert else 'unknown'}/10
Specialty gaps: {json.dumps(desert.get('specialty_gaps', []) if desert else [])}
Infrastructure gaps: {json.dumps(desert.get('infrastructure_gaps', []) if desert else [])}
Existing recommendations: {json.dumps(desert.get('recommendations', []) if desert else [])}

RELEVANT FACILITY DATA FROM DATABASE:
{context or "No additional context available."}

Generate ranked, specific, evidence-backed NGO operational recommendations."""

        try:
            response_text = self._call_llm_with_retry(
                system_prompt=SYSTEM_PROMPT,
                user_message=user_message,
                temperature=0.2,  # Slightly more creative for planning
            )
            clean = response_text.strip()
            if clean.startswith("```"):
                clean = clean.split("```")[1]
                if clean.startswith("json"):
                    clean = clean[4:]
            plan = json.loads(clean.strip())

        except Exception as e:
            logger.error("NGOPlanner failed", error=str(e))
            return {
                **state,
                "processing_errors": state.get("processing_errors", []) + [f"NGOPlanner: {str(e)}"],
            }

        elapsed_ms = int(time.monotonic() * 1000) - start_ms
        recommendations = plan.get("recommendations", [])

        # Attach RAG citations to recommendations
        for i, rec in enumerate(recommendations):
            if i < len(rag_citations):
                rec["supporting_evidence"] = [rag_citations[i]]

        step: ReasoningStep = {
            "step": len(state.get("reasoning_steps", [])) + 1,
            "agent": self.name,
            "action": "generate_ngo_recommendations",
            "input_summary": f"Planning query: {query[:100]}",
            "output_summary": (
                f"Generated {len(recommendations)} ranked recommendations. "
                f"{plan.get('summary', '')[:150]}"
            ),
            "citations": rag_citations,
            "confidence": 0.85,
            "timestamp_ms": elapsed_ms,
        }

        logger.info(
            "NGOPlanner: complete",
            recommendations=len(recommendations),
            elapsed_ms=elapsed_ms,
        )

        return {
            **state,
            "ngo_recommendations": recommendations,
            "ngo_recommendations_summary": plan.get("summary", ""),
            "reasoning_steps": [step],
            "all_citations": rag_citations,
        }
