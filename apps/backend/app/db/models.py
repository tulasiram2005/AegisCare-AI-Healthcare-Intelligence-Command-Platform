"""
SQLAlchemy ORM models for the Healthcare Intelligence Platform.
Uses SQLAlchemy 2.0 declarative style with typed columns.
pgvector extension provides the Vector type for embeddings.
"""
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Shared declarative base — all models inherit from this."""
    pass


# ── Enums ────────────────────────────────────────────────────────────────────

import enum


class FacilityType(str, enum.Enum):
    hospital = "hospital"
    clinic = "clinic"
    pharmacy = "pharmacy"
    doctor = "doctor"
    dentist = "dentist"


class OperatorType(str, enum.Enum):
    public = "public"
    private = "private"


class AffiliationType(str, enum.Enum):
    faith_tradition = "faith-tradition"
    philanthropy_legacy = "philanthropy-legacy"
    community = "community"
    academic = "academic"
    government = "government"


class AnomalyRisk(str, enum.Enum):
    critical = "critical"
    high = "high"
    moderate = "moderate"
    low = "low"
    none = "none"


class AgentStatus(str, enum.Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


# ── Facility Model ────────────────────────────────────────────────────────────


class Facility(Base):
    __tablename__ = "facilities"
    __table_args__ = (
        Index("ix_facilities_region", "address_state_or_region"),
        Index("ix_facilities_country", "address_country_code"),
        Index("ix_facilities_type", "facility_type_id"),
        Index("ix_facilities_lat_lon", "latitude", "longitude"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(500), nullable=False, index=True)

    # Contact
    phone_numbers: Mapped[list[str] | None] = mapped_column(ARRAY(String))
    official_phone: Mapped[str | None] = mapped_column(String(50))
    email: Mapped[str | None] = mapped_column(String(255))

    # Web
    official_website: Mapped[str | None] = mapped_column(String(500))

    # General
    year_established: Mapped[int | None] = mapped_column(Integer)
    accepts_volunteers: Mapped[bool | None] = mapped_column(Boolean)

    # Address
    address_line1: Mapped[str | None] = mapped_column(String(500))
    address_city: Mapped[str | None] = mapped_column(String(255))
    address_state_or_region: Mapped[str | None] = mapped_column(String(255))
    address_country: Mapped[str | None] = mapped_column(String(255))
    address_country_code: Mapped[str | None] = mapped_column(String(10))

    # Geospatial
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)

    # Facility-specific
    facility_type_id: Mapped[FacilityType | None] = mapped_column(
        Enum(FacilityType, name="facility_type_enum")
    )
    operator_type_id: Mapped[OperatorType | None] = mapped_column(
        Enum(OperatorType, name="operator_type_enum")
    )
    description: Mapped[str | None] = mapped_column(Text)
    number_doctors: Mapped[int | None] = mapped_column(Integer)
    capacity: Mapped[int | None] = mapped_column(Integer)

    # Raw free-form fields from the dataset
    raw_procedures: Mapped[str | None] = mapped_column(Text)
    raw_equipment: Mapped[str | None] = mapped_column(Text)
    raw_capability: Mapped[str | None] = mapped_column(Text)

    # IDP-extracted structured fields (populated by Document Parser Agent)
    specialties: Mapped[list[str] | None] = mapped_column(ARRAY(String))
    procedures: Mapped[list[str] | None] = mapped_column(ARRAY(String))
    equipment: Mapped[list[str] | None] = mapped_column(ARRAY(String))
    capabilities: Mapped[list[str] | None] = mapped_column(ARRAY(String))

    # IDP metadata
    idp_confidence_score: Mapped[float | None] = mapped_column(Float)
    idp_parsed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Validation / Anomaly
    anomaly_risk: Mapped[AnomalyRisk | None] = mapped_column(
        Enum(AnomalyRisk, name="anomaly_risk_enum")
    )
    anomaly_flags: Mapped[dict | None] = mapped_column(JSONB)
    validation_confidence: Mapped[float | None] = mapped_column(Float)
    validated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Medical Desert
    desert_score: Mapped[float | None] = mapped_column(Float)  # 0-10, 10 = most underserved
    desert_region: Mapped[str | None] = mapped_column(String(255))
    coverage_score: Mapped[float | None] = mapped_column(Float)  # 0-1

    # Source
    source_row_id: Mapped[str | None] = mapped_column(String(100), index=True)
    source_dataset: Mapped[str | None] = mapped_column(String(255))
    raw_source_text: Mapped[str | None] = mapped_column(Text)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    agent_runs: Mapped[list["AgentRun"]] = relationship(
        back_populates="facility", cascade="all, delete-orphan"
    )
    citations: Mapped[list["Citation"]] = relationship(
        back_populates="facility", cascade="all, delete-orphan"
    )


# ── Document Chunk Model ──────────────────────────────────────────────────────


class DocumentChunk(Base):
    """
    Stores text chunks from facility documents for RAG retrieval.
    The embedding column uses pgvector for similarity search.
    """
    __tablename__ = "document_chunks"
    __table_args__ = (
        Index("ix_chunks_facility_id", "facility_id"),
        Index("ix_chunks_chunk_type", "chunk_type"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    facility_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("facilities.id", ondelete="CASCADE"), nullable=False
    )
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    chunk_type: Mapped[str] = mapped_column(String(100))  # procedure|equipment|capability|general
    chunk_index: Mapped[int] = mapped_column(Integer, default=0)

    # Metadata for retrieval filtering
    metadata: Mapped[dict] = mapped_column(JSONB, default=dict)

    # Embedding stored in JSONB (for portability; switch to pgvector Vector type in prod)
    # In production with pgvector: use Vector(384) column type
    embedding_json: Mapped[list | None] = mapped_column(JSONB)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


# ── Agent Run Model ───────────────────────────────────────────────────────────


class AgentRun(Base):
    """
    Records every agent execution for tracing and explainability.
    Linked to MLflow runs for experiment tracking.
    """
    __tablename__ = "agent_runs"
    __table_args__ = (
        Index("ix_agent_runs_facility_id", "facility_id"),
        Index("ix_agent_runs_agent_type", "agent_type"),
        Index("ix_agent_runs_status", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    facility_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("facilities.id", ondelete="SET NULL"), nullable=True
    )

    # Agent identification
    agent_type: Mapped[str] = mapped_column(String(100), nullable=False)
    session_id: Mapped[str] = mapped_column(String(255), index=True)

    # MLflow linkage
    mlflow_run_id: Mapped[str | None] = mapped_column(String(255), index=True)
    mlflow_experiment_id: Mapped[str | None] = mapped_column(String(255))

    # Execution
    status: Mapped[AgentStatus] = mapped_column(
        Enum(AgentStatus, name="agent_status_enum"), default=AgentStatus.pending
    )
    input_data: Mapped[dict] = mapped_column(JSONB, default=dict)
    output_data: Mapped[dict | None] = mapped_column(JSONB)
    error_message: Mapped[str | None] = mapped_column(Text)

    # Reasoning trace — stores the full chain-of-thought steps
    reasoning_steps: Mapped[list | None] = mapped_column(JSONB)

    # Metrics
    confidence_score: Mapped[float | None] = mapped_column(Float)
    tokens_used: Mapped[int | None] = mapped_column(Integer)
    latency_ms: Mapped[int | None] = mapped_column(Integer)

    # Timestamps
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # Relationships
    facility: Mapped["Facility | None"] = relationship(back_populates="agent_runs")
    citations: Mapped[list["Citation"]] = relationship(
        back_populates="agent_run", cascade="all, delete-orphan"
    )


# ── Citation Model ────────────────────────────────────────────────────────────


class Citation(Base):
    """
    Row-level citations linking AI conclusions to source data.
    Every agent claim must have at least one citation.
    """
    __tablename__ = "citations"
    __table_args__ = (
        Index("ix_citations_agent_run_id", "agent_run_id"),
        Index("ix_citations_facility_id", "facility_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    agent_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("agent_runs.id", ondelete="CASCADE"), nullable=False
    )
    facility_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("facilities.id", ondelete="SET NULL"), nullable=True
    )

    # The specific claim this citation supports
    claim: Mapped[str] = mapped_column(Text, nullable=False)
    claim_type: Mapped[str] = mapped_column(String(100))  # anomaly|capability|desert|recommendation

    # Source provenance
    source_row_id: Mapped[str | None] = mapped_column(String(100))
    source_field: Mapped[str | None] = mapped_column(String(100))  # capability|equipment|procedure
    source_text: Mapped[str | None] = mapped_column(Text)  # The exact text that supports the claim

    # RAG retrieval provenance
    retrieved_chunk_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    retrieval_score: Mapped[float | None] = mapped_column(Float)

    # Confidence
    confidence: Mapped[float] = mapped_column(Float, default=0.0)

    # Agent step — which step in the reasoning chain produced this citation
    agent_step: Mapped[int | None] = mapped_column(Integer)
    agent_step_name: Mapped[str | None] = mapped_column(String(255))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # Relationships
    agent_run: Mapped["AgentRun"] = relationship(back_populates="citations")
    facility: Mapped["Facility | None"] = relationship(back_populates="citations")


# ── Medical Desert Model ──────────────────────────────────────────────────────


class MedicalDesertZone(Base):
    """
    Identified medical desert zones with geospatial boundaries.
    Produced by the Desert Detection Agent.
    """
    __tablename__ = "medical_desert_zones"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    region_name: Mapped[str] = mapped_column(String(255), nullable=False)
    country_code: Mapped[str] = mapped_column(String(10), nullable=False)

    # Geospatial centroid
    centroid_lat: Mapped[float] = mapped_column(Float, nullable=False)
    centroid_lon: Mapped[float] = mapped_column(Float, nullable=False)
    radius_km: Mapped[float] = mapped_column(Float)

    # Scoring
    desert_score: Mapped[float] = mapped_column(Float)  # 0-10
    emergency_readiness_score: Mapped[float] = mapped_column(Float)  # 0-10
    specialty_coverage_score: Mapped[float] = mapped_column(Float)  # 0-1
    population_at_risk: Mapped[int | None] = mapped_column(Integer)

    # Gap analysis
    missing_specialties: Mapped[list[str] | None] = mapped_column(ARRAY(String))
    nearest_facility_km: Mapped[float | None] = mapped_column(Float)
    nearest_facility_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))

    # NGO Recommendations
    recommended_intervention: Mapped[str | None] = mapped_column(Text)
    intervention_priority: Mapped[int | None] = mapped_column(Integer)  # 1-5

    # Detection metadata
    detected_by_run_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    detection_confidence: Mapped[float | None] = mapped_column(Float)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
