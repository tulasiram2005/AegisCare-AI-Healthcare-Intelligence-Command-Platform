"""
LangGraph orchestration graph — wires all agents into a stateful pipeline.

Pipeline flow:
document_parser → validation_agent → capability_reasoner → desert_detector → ngo_planner → END

Supports:
- Conditional routing (skip desert/ngo if parsing critically fails)
- MLflow experiment tracking for the full run
- Full state accumulation across all agents
"""
from __future__ import annotations

import time
import uuid
from typing import Any

from langgraph.graph import StateGraph, END

from app.agents.document_parser import DocumentParserAgent
from app.agents.validation_agent import ValidationAgent
from app.agents.capability_reasoner import CapabilityReasonerAgent
from app.agents.desert_detector import DesertDetectorAgent
from app.agents.ngo_planner import NGOPlannerAgent
from app.agents.state import AgentState
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

try:
    import mlflow
except Exception:  # pragma: no cover - optional runtime dependency
    mlflow = None


def should_continue_after_parse(state: AgentState) -> str:
    """Conditional edge: abort pipeline if parsing critically failed."""
    errors = state.get("processing_errors", [])
    entities = state.get("extracted_entities")

    if not entities and len(errors) > 0:
        logger.warning("Aborting pipeline — document parsing failed", errors=errors)
        return "end"
    return "validate"


def build_pipeline() -> StateGraph:
    """Construct and compile the LangGraph agent pipeline."""

    # Instantiate agents
    parser = DocumentParserAgent()
    validator = ValidationAgent()
    reasoner = CapabilityReasonerAgent()
    detector = DesertDetectorAgent()
    planner = NGOPlannerAgent()

    # Wrap each agent's run() for LangGraph compatibility
    def run_parser(state: AgentState) -> dict:
        return parser.run(state)

    def run_validator(state: AgentState) -> dict:
        return validator.run(state)

    def run_reasoner(state: AgentState) -> dict:
        return reasoner.run(state)

    def run_detector(state: AgentState) -> dict:
        return detector.run(state)

    def run_planner(state: AgentState) -> dict:
        return planner.run(state)

    # Build graph
    graph = StateGraph(AgentState)

    graph.add_node("parse", run_parser)
    graph.add_node("validate", run_validator)
    graph.add_node("reason", run_reasoner)
    graph.add_node("detect", run_detector)
    graph.add_node("plan", run_planner)

    graph.set_entry_point("parse")

    graph.add_conditional_edges(
        "parse",
        should_continue_after_parse,
        {"validate": "validate", "end": END},
    )
    graph.add_edge("validate", "reason")
    graph.add_edge("reason", "detect")
    graph.add_edge("detect", "plan")
    graph.add_edge("plan", END)

    return graph.compile()


# Singleton compiled pipeline
_pipeline = None


def get_pipeline():
    global _pipeline
    if _pipeline is None:
        _pipeline = build_pipeline()
    return _pipeline


async def run_idp_pipeline(
    raw_text: str,
    facility_id: str | None = None,
    facility_name: str | None = None,
    region: str | None = None,
    ngo_query: str | None = None,
) -> dict[str, Any]:
    """
    Execute the full IDP agent pipeline.

    Returns the final AgentState after all agents have run.
    """
    pipeline = get_pipeline()
    run_id = str(uuid.uuid4())
    start_total = time.monotonic()

    initial_state: AgentState = {
        "raw_text": raw_text,
        "facility_id": facility_id,
        "facility_name": facility_name or "Unknown Facility",
        "region": region or "Unknown Region",
        "reasoning_steps": [],
        "all_citations": [],
        "extracted_entities": None,
        "validation_result": None,
        "capability_assessment": None,
        "desert_analysis": None,
        "ngo_recommendations": None,
        "retrieved_context": [],
        "final_confidence": 0.0,
        "final_anomaly_risk": 0.0,
        "processing_errors": [],
        "mlflow_run_id": None,
        "ngo_query": ngo_query,  # type: ignore[typeddict-unknown-key]
    }

    logger.info(
        "Starting IDP pipeline",
        facility=facility_name,
        region=region,
        run_id=run_id,
    )

    async def invoke_pipeline() -> dict[str, Any]:
        import asyncio

        final_state = await asyncio.get_event_loop().run_in_executor(
            None,
            lambda: pipeline.invoke(initial_state),
        )
        final_state["processing_time_ms"] = int((time.monotonic() - start_total) * 1000)
        return final_state

    try:
        if settings.mlflow_enabled and mlflow is not None:
            try:
                mlflow.set_tracking_uri(settings.mlflow_tracking_uri)
                mlflow.set_experiment(settings.mlflow_experiment_name)
            except Exception as e:
                logger.warning("MLflow setup failed; continuing without MLflow", error=str(e))
            else:
                with mlflow.start_run(run_name=f"idp_{facility_name}_{run_id[:8]}") as mlflow_run:
                    mlflow.log_params({
                        "facility_name": facility_name or "Unknown",
                        "region": region or "Unknown",
                        "text_length": len(raw_text),
                        "llm_provider": settings.llm_provider,
                    })

                    final_state = await invoke_pipeline()

                    mlflow.log_metrics({
                        "confidence_score": final_state.get("final_confidence", 0),
                        "anomaly_risk": final_state.get("final_anomaly_risk", 0),
                        "desert_index": (final_state.get("desert_analysis") or {}).get("desert_index", 0),
                        "total_time_ms": final_state["processing_time_ms"],
                        "reasoning_steps": len(final_state.get("reasoning_steps", [])),
                    })

                    final_state["mlflow_run_id"] = mlflow_run.info.run_id
                    logger.info(
                        "IDP pipeline complete",
                        facility=facility_name,
                        steps=len(final_state.get("reasoning_steps", [])),
                        confidence=final_state.get("final_confidence"),
                        desert_index=(final_state.get("desert_analysis") or {}).get("desert_index"),
                        elapsed_ms=final_state["processing_time_ms"],
                    )
                    return final_state

        if settings.mlflow_enabled and mlflow is None:
            logger.warning("MLflow enabled but package is unavailable; continuing without tracking")

        final_state = await invoke_pipeline()
        logger.info(
            "IDP pipeline complete",
            facility=facility_name,
            steps=len(final_state.get("reasoning_steps", [])),
            confidence=final_state.get("final_confidence"),
            desert_index=(final_state.get("desert_analysis") or {}).get("desert_index"),
            elapsed_ms=final_state["processing_time_ms"],
        )
        return final_state

    except Exception as e:
        logger.error("IDP pipeline failed", error=str(e), facility=facility_name)
        raise
