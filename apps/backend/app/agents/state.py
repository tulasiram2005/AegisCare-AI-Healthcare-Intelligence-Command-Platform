"""
LangGraph shared state model for the healthcare intelligence agent pipeline.
All agents read from and write to this typed state dict.
"""
from __future__ import annotations

from typing import Optional, TypedDict, Annotated, NotRequired
import operator


class ReasoningStep(TypedDict):
    step: int
    agent: str
    action: str
    input_summary: str
    output_summary: str
    citations: list[dict]
    confidence: Optional[float]
    timestamp_ms: Optional[int]


class Citation(TypedDict):
    row_id: Optional[str]
    source_text: str
    relevance_score: float
    agent_step: Optional[str]
    facility: Optional[str]
    region: Optional[str]


class ExtractedEntities(TypedDict):
    specialties: list[str]
    procedures: list[str]
    equipment: list[str]
    capabilities: list[str]
    staffing_notes: list[str]
    infrastructure_notes: list[str]


class ValidationResult(TypedDict):
    flags: list[str]
    confidence_score: float
    anomaly_risk_score: float
    contradictions: list[dict]


class CapabilityAssessment(TypedDict):
    verified_capabilities: list[str]
    downgraded_capabilities: list[str]
    unsupported_claims: list[str]
    true_care_level: str  # basic | secondary | tertiary | specialized


class DesertAnalysis(TypedDict):
    desert_index: float
    emergency_readiness: float
    specialty_gaps: list[str]
    infrastructure_gaps: list[str]
    nearest_referral_km: Optional[float]
    recommendations: list[str]


# ── Main pipeline state ────────────────────────────────────────────────────

class AgentState(TypedDict):
    # Input
    raw_text: str
    facility_id: Optional[str]
    facility_name: Optional[str]
    region: Optional[str]

    # Accumulate reasoning steps across agents
    reasoning_steps: Annotated[list[ReasoningStep], operator.add]
    all_citations: Annotated[list[Citation], operator.add]

    # Agent outputs — populated sequentially
    extracted_entities: Optional[ExtractedEntities]
    validation_result: Optional[ValidationResult]
    capability_assessment: Optional[CapabilityAssessment]
    desert_analysis: Optional[DesertAnalysis]
    ngo_recommendations: Optional[list[dict]]
    ngo_recommendations_summary: NotRequired[str]

    # Retrieval context from RAG
    retrieved_context: list[dict]

    # Final outputs
    final_confidence: float
    final_anomaly_risk: float
    processing_errors: list[str]
    mlflow_run_id: Optional[str]
    processing_time_ms: NotRequired[int]
