"""
Pydantic v2 schemas for the Facility domain.
These are the typed API contracts — request/response shapes.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, ConfigDict


class FacilityBase(BaseModel):
    name: str
    facility_type: str
    operator_type: Optional[str] = None
    description: Optional[str] = None
    address_city: Optional[str] = None
    address_region: Optional[str] = None
    address_country: str = "Ghana"
    address_country_code: str = "GH"
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    number_doctors: Optional[int] = None
    capacity_beds: Optional[int] = None
    specialties: list[str] = Field(default_factory=list)
    procedures: list[str] = Field(default_factory=list)
    equipment: list[str] = Field(default_factory=list)
    capabilities: list[str] = Field(default_factory=list)


class FacilityCreate(FacilityBase):
    raw_text: Optional[str] = None
    external_id: Optional[str] = None


class FacilityUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    number_doctors: Optional[int] = None
    capacity_beds: Optional[int] = None
    specialties: Optional[list[str]] = None
    procedures: Optional[list[str]] = None
    equipment: Optional[list[str]] = None
    capabilities: Optional[list[str]] = None


class FacilityRead(FacilityBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    external_id: Optional[str] = None
    raw_text: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class FacilityListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    facility_type: str
    address_region: Optional[str] = None
    address_city: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    specialties: list[str] = Field(default_factory=list)
    capacity_beds: Optional[int] = None
    number_doctors: Optional[int] = None


class FacilityListResponse(BaseModel):
    items: list[FacilityListItem]
    total: int
    page: int
    page_size: int


# ── IDP Schemas ───────────────────────────────────────────────────────────

class IDPRequest(BaseModel):
    """Request to run the IDP agent pipeline on free-form text."""
    raw_text: str = Field(..., min_length=10, max_length=50_000)
    facility_id: Optional[uuid.UUID] = None
    facility_name: Optional[str] = None
    region: Optional[str] = None
    save_result: bool = Field(default=True)


class CitationItem(BaseModel):
    row_id: Optional[str] = None
    source_text: str
    relevance_score: float
    agent_step: Optional[str] = None


class ReasoningStep(BaseModel):
    step: int
    agent: str
    action: str
    input_summary: str
    output_summary: str
    citations: list[CitationItem] = Field(default_factory=list)
    confidence: Optional[float] = None
    timestamp_ms: Optional[int] = None


class IDPResponse(BaseModel):
    facility_id: Optional[uuid.UUID] = None
    extracted_specialties: list[str]
    extracted_procedures: list[str]
    extracted_equipment: list[str]
    extracted_capabilities: list[str]
    confidence_score: float
    anomaly_risk_score: float
    validation_flags: list[str]
    reasoning_trace: list[ReasoningStep]
    citations: list[CitationItem]
    mlflow_run_id: Optional[str] = None
    processing_time_ms: int


# ── Desert / Analytics Schemas ────────────────────────────────────────────

class DesertScoreRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    facility_id: Optional[uuid.UUID] = None
    region: str
    overall_desert_index: float
    emergency_readiness_score: Optional[float] = None
    specialty_coverage_score: Optional[float] = None
    infrastructure_score: Optional[float] = None
    geographic_accessibility_score: Optional[float] = None
    missing_specialties: list[str] = Field(default_factory=list)
    nearest_referral_km: Optional[float] = None
    population_served: Optional[int] = None
    evidence: list[str] = Field(default_factory=list)
    computed_at: datetime


class AnomalyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    facility_id: uuid.UUID
    facility_name: Optional[str] = None
    anomaly_type: str
    severity: str
    confidence: float
    description: str
    evidence: list[str] = Field(default_factory=list)
    reasoning: Optional[str] = None
    reviewed: bool
    detected_at: datetime


class RegionSummary(BaseModel):
    region: str
    facility_count: int
    total_beds: Optional[int] = None
    total_doctors: Optional[int] = None
    desert_index: Optional[float] = None
    emergency_readiness: Optional[float] = None
    top_specialties: list[str] = Field(default_factory=list)
    anomaly_count: int = 0
    critical_gaps: list[str] = Field(default_factory=list)


# ── NGO Planning Schemas ──────────────────────────────────────────────────

class NGOQueryRequest(BaseModel):
    query: str = Field(..., min_length=5, max_length=2000)
    region_filter: Optional[str] = None
    include_citations: bool = True
    max_recommendations: int = Field(default=5, ge=1, le=20)


class NGORecommendation(BaseModel):
    rank: int
    action: str
    target_region: str
    rationale: str
    expected_impact: str
    priority: str  # critical | high | medium | low
    supporting_evidence: list[CitationItem] = Field(default_factory=list)
    confidence: float


class NGOQueryResponse(BaseModel):
    query: str
    summary: str
    recommendations: list[NGORecommendation]
    reasoning_trace: list[ReasoningStep]
    citations: list[CitationItem]
    processing_time_ms: int
