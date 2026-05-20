"""
Core facility models — maps to the Virtue Foundation Ghana schema.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean, DateTime, Float, ForeignKey, Index, Integer,
    String, Text, func, JSON, Enum as SAEnum
)
from sqlalchemy.dialects.postgresql import UUID, ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


class Facility(Base):
    __tablename__ = "facilities"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    external_id: Mapped[Optional[str]] = mapped_column(String(128), unique=True, index=True)

    # Identity
    name: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    facility_type: Mapped[str] = mapped_column(
        SAEnum("hospital", "clinic", "pharmacy", "doctor", "dentist",
               name="facility_type_enum"),
        nullable=False,
    )
    operator_type: Mapped[Optional[str]] = mapped_column(
        SAEnum("public", "private", name="operator_type_enum")
    )
    description: Mapped[Optional[str]] = mapped_column(Text)
    year_established: Mapped[Optional[int]] = mapped_column(Integer)
    accepts_volunteers: Mapped[bool] = mapped_column(Boolean, default=False)

    # Contact
    phone_numbers: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    official_phone: Mapped[Optional[str]] = mapped_column(String(32))
    email: Mapped[Optional[str]] = mapped_column(String(256))
    official_website: Mapped[Optional[str]] = mapped_column(String(512))

    # Address / Geo
    address_line1: Mapped[Optional[str]] = mapped_column(String(256))
    address_city: Mapped[Optional[str]] = mapped_column(String(128), index=True)
    address_region: Mapped[Optional[str]] = mapped_column(String(128), index=True)
    address_country: Mapped[str] = mapped_column(String(128), default="Ghana")
    address_country_code: Mapped[str] = mapped_column(String(4), default="GH")
    latitude: Mapped[Optional[float]] = mapped_column(Float)
    longitude: Mapped[Optional[float]] = mapped_column(Float)

    # Capacity
    area_sqm: Mapped[Optional[int]] = mapped_column(Integer)
    number_doctors: Mapped[Optional[int]] = mapped_column(Integer)
    capacity_beds: Mapped[Optional[int]] = mapped_column(Integer)

    # Medical data — free-form IDP-extracted fields
    specialties: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    procedures: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    equipment: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    capabilities: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    affiliation_types: Mapped[Optional[list]] = mapped_column(JSONB, default=list)

    # Raw source text (for RAG / re-parsing)
    raw_text: Mapped[Optional[str]] = mapped_column(Text)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    idp_results: Mapped[list["IDPResult"]] = relationship(
        back_populates="facility", cascade="all, delete-orphan"
    )
    desert_scores: Mapped[list["DesertScore"]] = relationship(
        back_populates="facility", cascade="all, delete-orphan"
    )
    anomalies: Mapped[list["Anomaly"]] = relationship(
        back_populates="facility", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_facilities_region_type", "address_region", "facility_type"),
        Index("ix_facilities_geo", "latitude", "longitude"),
    )

    def __repr__(self) -> str:
        return f"<Facility {self.name!r} [{self.address_region}]>"


class IDPResult(Base):
    """Stores structured extraction output from the IDP agent pipeline."""
    __tablename__ = "idp_results"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    facility_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("facilities.id", ondelete="CASCADE"), index=True
    )

    # Agent outputs
    extracted_specialties: Mapped[Optional[list]] = mapped_column(JSONB)
    extracted_procedures: Mapped[Optional[list]] = mapped_column(JSONB)
    extracted_equipment: Mapped[Optional[list]] = mapped_column(JSONB)
    extracted_capabilities: Mapped[Optional[list]] = mapped_column(JSONB)

    # Validation
    confidence_score: Mapped[Optional[float]] = mapped_column(Float)
    anomaly_risk_score: Mapped[Optional[float]] = mapped_column(Float)
    validation_flags: Mapped[Optional[list]] = mapped_column(JSONB, default=list)

    # Reasoning chain (full LangGraph trace)
    reasoning_trace: Mapped[Optional[dict]] = mapped_column(JSONB)
    citations: Mapped[Optional[list]] = mapped_column(JSONB, default=list)

    # MLflow
    mlflow_run_id: Mapped[Optional[str]] = mapped_column(String(64))
    mlflow_experiment_id: Mapped[Optional[str]] = mapped_column(String(64))

    agent_version: Mapped[str] = mapped_column(String(32), default="1.0.0")
    processing_time_ms: Mapped[Optional[int]] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    facility: Mapped["Facility"] = relationship(back_populates="idp_results")


class DesertScore(Base):
    """Medical desert index for a facility/region, computed by the Desert Detection agent."""
    __tablename__ = "desert_scores"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    facility_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("facilities.id", ondelete="CASCADE"), nullable=True
    )
    region: Mapped[str] = mapped_column(String(128), index=True)

    # Scoring dimensions (0-10, higher = worse access)
    overall_desert_index: Mapped[float] = mapped_column(Float, nullable=False)
    emergency_readiness_score: Mapped[Optional[float]] = mapped_column(Float)
    specialty_coverage_score: Mapped[Optional[float]] = mapped_column(Float)
    infrastructure_score: Mapped[Optional[float]] = mapped_column(Float)
    geographic_accessibility_score: Mapped[Optional[float]] = mapped_column(Float)

    # Missing specialties
    missing_specialties: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    nearest_referral_km: Mapped[Optional[float]] = mapped_column(Float)
    population_served: Mapped[Optional[int]] = mapped_column(Integer)

    evidence: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    facility: Mapped[Optional["Facility"]] = relationship(back_populates="desert_scores")

    __table_args__ = (
        Index("ix_desert_scores_region_index", "region", "overall_desert_index"),
    )


class Anomaly(Base):
    """Infrastructure anomaly flagged by the Validation or Capability Reasoning agent."""
    __tablename__ = "anomalies"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    facility_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("facilities.id", ondelete="CASCADE"), index=True
    )

    anomaly_type: Mapped[str] = mapped_column(String(128), index=True)
    severity: Mapped[str] = mapped_column(
        SAEnum("low", "medium", "high", "critical", name="anomaly_severity_enum")
    )
    confidence: Mapped[float] = mapped_column(Float)
    description: Mapped[str] = mapped_column(Text)
    evidence: Mapped[Optional[list]] = mapped_column(JSONB, default=list)
    reasoning: Mapped[Optional[str]] = mapped_column(Text)

    # Human-in-the-loop validation
    reviewed: Mapped[bool] = mapped_column(Boolean, default=False)
    review_outcome: Mapped[Optional[str]] = mapped_column(String(32))
    reviewer_note: Mapped[Optional[str]] = mapped_column(Text)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    facility: Mapped["Facility"] = relationship(back_populates="anomalies")


class DocumentChunk(Base):
    """Vector-indexed chunk from facility raw text, used by the RAG pipeline."""
    __tablename__ = "document_chunks"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    facility_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("facilities.id", ondelete="CASCADE"), index=True
    )

    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    chunk_index: Mapped[int] = mapped_column(Integer)
    chunk_type: Mapped[str] = mapped_column(String(64))  # capability, equipment, procedure, etc.

    # Vector store reference
    vector_id: Mapped[Optional[str]] = mapped_column(String(128), unique=True)
    embedding_model: Mapped[Optional[str]] = mapped_column(String(128))

    metadata_: Mapped[Optional[dict]] = mapped_column("metadata", JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    __table_args__ = (
        Index("ix_document_chunks_facility_type", "facility_id", "chunk_type"),
    )
