"""
Centralized exception hierarchy for the Healthcare Intelligence Platform.

All domain exceptions derive from HealthcareIntelligenceError so they can
be caught and handled uniformly by the FastAPI exception handlers.
"""
from __future__ import annotations

from typing import Any


class HealthcareIntelligenceError(Exception):
    """Base exception for all platform errors."""

    def __init__(
        self,
        message: str,
        status_code: int = 500,
        error_code: str = "INTERNAL_ERROR",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.details = details or {}


# --- HTTP / API Errors -------------------------------------------------------

class NotFoundError(HealthcareIntelligenceError):
    def __init__(self, resource: str, identifier: Any) -> None:
        super().__init__(
            message=f"{resource} with identifier '{identifier}' not found.",
            status_code=404,
            error_code="NOT_FOUND",
            details={"resource": resource, "identifier": str(identifier)},
        )


class ValidationError(HealthcareIntelligenceError):
    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(
            message=message,
            status_code=422,
            error_code="VALIDATION_ERROR",
            details={"field": field} if field else {},
        )


class ConflictError(HealthcareIntelligenceError):
    def __init__(self, message: str) -> None:
        super().__init__(message=message, status_code=409, error_code="CONFLICT")


class UnauthorizedError(HealthcareIntelligenceError):
    def __init__(self, message: str = "Authentication required.") -> None:
        super().__init__(message=message, status_code=401, error_code="UNAUTHORIZED")


class ForbiddenError(HealthcareIntelligenceError):
    def __init__(self, message: str = "Insufficient permissions.") -> None:
        super().__init__(message=message, status_code=403, error_code="FORBIDDEN")


class RateLimitError(HealthcareIntelligenceError):
    def __init__(self) -> None:
        super().__init__(
            message="Rate limit exceeded. Please slow down.",
            status_code=429,
            error_code="RATE_LIMIT_EXCEEDED",
        )


# --- AI / Agent Errors -------------------------------------------------------

class AgentError(HealthcareIntelligenceError):
    """Raised when an AI agent fails to complete execution."""

    def __init__(self, agent_name: str, reason: str) -> None:
        super().__init__(
            message=f"Agent '{agent_name}' failed: {reason}",
            status_code=500,
            error_code="AGENT_ERROR",
            details={"agent": agent_name, "reason": reason},
        )


class AgentTimeoutError(AgentError):
    def __init__(self, agent_name: str, timeout_seconds: int) -> None:
        super().__init__(
            agent_name=agent_name,
            reason=f"Exceeded timeout of {timeout_seconds}s",
        )
        self.error_code = "AGENT_TIMEOUT"


class LLMError(HealthcareIntelligenceError):
    """Raised when the LLM API call fails."""

    def __init__(self, message: str, retryable: bool = True) -> None:
        super().__init__(
            message=f"LLM error: {message}",
            status_code=502,
            error_code="LLM_ERROR",
            details={"retryable": retryable},
        )


class LowConfidenceError(HealthcareIntelligenceError):
    """Raised when an agent output falls below confidence threshold."""

    def __init__(self, confidence: float, threshold: float) -> None:
        super().__init__(
            message=f"Output confidence {confidence:.2f} below threshold {threshold:.2f}.",
            status_code=422,
            error_code="LOW_CONFIDENCE",
            details={"confidence": confidence, "threshold": threshold},
        )


# --- RAG / Retrieval Errors --------------------------------------------------

class EmbeddingError(HealthcareIntelligenceError):
    def __init__(self, message: str) -> None:
        super().__init__(
            message=f"Embedding generation failed: {message}",
            status_code=500,
            error_code="EMBEDDING_ERROR",
        )


class VectorStoreError(HealthcareIntelligenceError):
    def __init__(self, message: str) -> None:
        super().__init__(
            message=f"Vector store operation failed: {message}",
            status_code=500,
            error_code="VECTOR_STORE_ERROR",
        )


class DocumentIngestionError(HealthcareIntelligenceError):
    def __init__(self, document_id: str, reason: str) -> None:
        super().__init__(
            message=f"Document '{document_id}' ingestion failed: {reason}",
            status_code=422,
            error_code="INGESTION_ERROR",
            details={"document_id": document_id, "reason": reason},
        )


# --- Database Errors ---------------------------------------------------------

class DatabaseError(HealthcareIntelligenceError):
    def __init__(self, message: str) -> None:
        super().__init__(
            message=f"Database operation failed: {message}",
            status_code=500,
            error_code="DATABASE_ERROR",
        )
