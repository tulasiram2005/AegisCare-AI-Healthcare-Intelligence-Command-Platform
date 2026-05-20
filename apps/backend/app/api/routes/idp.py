"""
IDP Agent API — triggers the full LangGraph pipeline, streams results,
persists to DB, returns structured response with citations and traces.
"""
from __future__ import annotations

import time
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.orchestrator import run_idp_pipeline
from app.db.database import get_db
from app.db.models import Anomaly, DesertScore, Facility, IDPResult
from app.schemas.facility import (
    CitationItem, IDPRequest, IDPResponse, NGOQueryRequest, NGOQueryResponse,
    NGORecommendation, ReasoningStep,
)
from app.core.logging import get_logger
from app.services.rag.chunker import chunk_medical_text
from app.services.rag.vector_store import get_vector_store

router = APIRouter()
logger = get_logger(__name__)


@router.post("/parse", response_model=IDPResponse)
async def run_idp(
    request: IDPRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Execute the full IDP agent pipeline on free-form medical text.

    Pipeline: DocumentParser → Validation → CapabilityReasoner → DesertDetector → NGOPlanner

    Returns structured extraction with confidence scores, validation flags,
    full reasoning trace, and row-level citations.
    """
    start_ms = int(time.monotonic() * 1000)

    # Resolve facility name from DB if facility_id provided
    facility_name = request.facility_name
    if request.facility_id:
        facility = await db.get(Facility, request.facility_id)
        if facility:
            facility_name = facility.name

    try:
        final_state = await run_idp_pipeline(
            raw_text=request.raw_text,
            facility_id=str(request.facility_id) if request.facility_id else None,
            facility_name=facility_name,
            region=request.region,
        )
    except Exception as e:
        logger.error("IDP pipeline execution failed", error=str(e))
        raise HTTPException(status_code=500, detail=f"Agent pipeline failed: {str(e)}")

    if final_state.get("processing_errors"):
        logger.error("IDP pipeline completed with processing errors", errors=final_state["processing_errors"])
        raise HTTPException(
            status_code=502,
            detail={"message": "Agent pipeline could not produce a complete result", "errors": final_state["processing_errors"]},
        )

    elapsed_ms = int(time.monotonic() * 1000) - start_ms

    entities = final_state.get("extracted_entities") or {}
    validation = final_state.get("validation_result") or {}
    capability = final_state.get("capability_assessment") or {}

    # ── Persist results to DB in background ────────────────────────────
    if request.save_result and request.facility_id:
        background_tasks.add_task(
            _persist_idp_results,
            db=db,
            facility_id=request.facility_id,
            final_state=final_state,
            elapsed_ms=elapsed_ms,
        )

    # ── Index facility text in vector store ────────────────────────────
    background_tasks.add_task(
        _index_facility_text,
        raw_text=request.raw_text,
        facility_id=str(request.facility_id) if request.facility_id else None,
        facility_name=facility_name,
        region=request.region,
    )

    # ── Build response ─────────────────────────────────────────────────
    reasoning_steps = [
        ReasoningStep(**step) for step in final_state.get("reasoning_steps", [])
    ]
    citations = [
        CitationItem(**c) for c in final_state.get("all_citations", [])
    ]

    return IDPResponse(
        facility_id=request.facility_id,
        extracted_specialties=entities.get("specialties", []),
        extracted_procedures=entities.get("procedures", []),
        extracted_equipment=entities.get("equipment", []),
        extracted_capabilities=capability.get("verified_capabilities", []),
        confidence_score=final_state.get("final_confidence", 0.0),
        anomaly_risk_score=final_state.get("final_anomaly_risk", 0.0),
        validation_flags=validation.get("flags", []),
        reasoning_trace=reasoning_steps,
        citations=citations,
        mlflow_run_id=final_state.get("mlflow_run_id"),
        processing_time_ms=elapsed_ms,
    )


@router.post("/query", response_model=NGOQueryResponse)
async def ngo_query(
    request: NGOQueryRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Natural language NGO planning query.
    Answers questions like: 'Where should mobile surgical units be deployed?'
    Returns ranked recommendations with evidence and citations.
    """
    start_ms = int(time.monotonic() * 1000)

    # Build a minimal pipeline state for query-only mode
    from app.agents.ngo_planner import NGOPlannerAgent
    from app.services.rag.vector_store import get_vector_store

    planner = NGOPlannerAgent()
    vector_store = get_vector_store()

    # RAG retrieval for query context
    retrieved = vector_store.search(
        query=request.query,
        top_k=request.max_recommendations + 2,
        region_filter=request.region_filter,
        similarity_threshold=0.55,
    )
    rag_citations = [r.to_citation() for r in retrieved]
    context = "\n".join([
        f"- [{r.facility_name}, {r.region}]: {r.text[:200]}"
        for r in retrieved
    ])

    minimal_state = {
        "raw_text": request.query,
        "facility_id": None,
        "facility_name": "System Query",
        "region": request.region_filter or "All Ghana",
        "ngo_query": request.query,
        "reasoning_steps": [],
        "all_citations": rag_citations,
        "extracted_entities": None,
        "validation_result": None,
        "capability_assessment": None,
        "desert_analysis": None,
        "ngo_recommendations": None,
        "retrieved_context": rag_citations,
        "final_confidence": 0.0,
        "final_anomaly_risk": 0.0,
        "processing_errors": [],
        "mlflow_run_id": None,
    }

    import asyncio
    result_state = await asyncio.get_event_loop().run_in_executor(
        None, lambda: planner.run(minimal_state)
    )

    if result_state.get("processing_errors"):
        logger.error("NGO query failed during planning", errors=result_state["processing_errors"])
        raise HTTPException(
            status_code=502,
            detail={"message": "NGO planning could not produce a complete result", "errors": result_state["processing_errors"]},
        )

    elapsed_ms = int(time.monotonic() * 1000) - start_ms
    raw_recs = result_state.get("ngo_recommendations", [])

    recommendations = [
        NGORecommendation(
            rank=rec.get("rank", i + 1),
            action=rec.get("action", ""),
            target_region=rec.get("target_region", ""),
            rationale=rec.get("rationale", ""),
            expected_impact=rec.get("expected_impact", ""),
            priority=rec.get("priority", "medium"),
            supporting_evidence=[CitationItem(**c) for c in rec.get("supporting_evidence", []) if isinstance(c, dict)],
            confidence=float(rec.get("confidence", 0.7)),
        )
        for i, rec in enumerate(raw_recs[:request.max_recommendations])
    ]

    steps = [ReasoningStep(**s) for s in result_state.get("reasoning_steps", [])]
    all_citations = [CitationItem(**c) for c in result_state.get("all_citations", [])]

    return NGOQueryResponse(
        query=request.query,
        summary=result_state.get("ngo_recommendations_summary") or "No recommendation summary was generated.",
        recommendations=recommendations,
        reasoning_trace=steps,
        citations=all_citations[:10] if request.include_citations else [],
        processing_time_ms=elapsed_ms,
    )


async def _persist_idp_results(
    db: AsyncSession,
    facility_id: uuid.UUID,
    final_state: dict,
    elapsed_ms: int,
) -> None:
    """Background task: save IDP results and anomalies to PostgreSQL."""
    try:
        entities = final_state.get("extracted_entities") or {}
        validation = final_state.get("validation_result") or {}
        capability = final_state.get("capability_assessment") or {}
        desert = final_state.get("desert_analysis") or {}

        # Save IDPResult
        idp_result = IDPResult(
            facility_id=facility_id,
            extracted_specialties=entities.get("specialties", []),
            extracted_procedures=entities.get("procedures", []),
            extracted_equipment=entities.get("equipment", []),
            extracted_capabilities=capability.get("verified_capabilities", []),
            confidence_score=final_state.get("final_confidence", 0),
            anomaly_risk_score=final_state.get("final_anomaly_risk", 0),
            validation_flags=validation.get("flags", []),
            reasoning_trace={"steps": final_state.get("reasoning_steps", [])},
            citations=final_state.get("all_citations", []),
            mlflow_run_id=final_state.get("mlflow_run_id"),
            processing_time_ms=elapsed_ms,
        )
        db.add(idp_result)

        # Save desert score if available
        if desert.get("desert_index") is not None:
            desert_score = DesertScore(
                facility_id=facility_id,
                region=final_state.get("region", "Unknown"),
                overall_desert_index=desert["desert_index"],
                emergency_readiness_score=desert.get("emergency_readiness"),
                missing_specialties=desert.get("specialty_gaps", []),
                evidence=desert.get("recommendations", []),
            )
            db.add(desert_score)

        # Save anomalies from validation flags
        for flag in validation.get("flags", [])[:5]:  # limit to 5 per run
            anomaly = Anomaly(
                facility_id=facility_id,
                anomaly_type="capability_inconsistency",
                severity="high" if validation.get("anomaly_risk_score", 0) > 0.7 else "medium",
                confidence=validation.get("anomaly_risk_score", 0.5),
                description=flag,
                evidence=validation.get("contradictions", []),
                reasoning=str(validation.get("flags", [])),
            )
            db.add(anomaly)

        await db.commit()
        logger.info("Persisted IDP results to DB", facility_id=str(facility_id))
    except Exception as e:
        logger.error("Failed to persist IDP results", error=str(e))


def _index_facility_text(
    raw_text: str,
    facility_id: str | None,
    facility_name: str | None,
    region: str | None,
) -> None:
    """Background task: chunk and index facility text in vector store."""
    try:
        chunks = chunk_medical_text(
            text=raw_text,
            facility_id=facility_id,
            facility_name=facility_name,
            region=region,
        )
        if chunks:
            vs = get_vector_store()
            vs.add_chunks(chunks)
            logger.info("Indexed facility text", facility=facility_name, chunks=len(chunks))
    except Exception as e:
        logger.error("Failed to index facility text", error=str(e))
