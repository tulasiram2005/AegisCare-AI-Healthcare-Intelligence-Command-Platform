"""
Base agent class providing:
- Anthropic client management
- MLflow step logging
- Structured citation extraction
- Retry logic with tenacity
- Timing instrumentation
"""
from __future__ import annotations

import time
import uuid
from abc import ABC, abstractmethod
from typing import Any, Optional

from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.core.config import settings
from app.core.logging import get_logger
from app.services.llm import LLMClient

logger = get_logger(__name__)

try:
    import mlflow
except Exception:  # pragma: no cover - depends on optional runtime install
    mlflow = None


class BaseAgent(ABC):
    """All healthcare intelligence agents extend this class."""

    name: str = "base_agent"

    def __init__(self) -> None:
        self._client = LLMClient()

    def _call_llm(
        self,
        system_prompt: str,
        user_message: str,
        temperature: float = 0.1,
        max_tokens: Optional[int] = None,
    ) -> str:
        """
        Call the Anthropic API with retry logic.
        Low temperature for deterministic healthcare reasoning.
        """
        return self._client.complete(
            system_prompt=system_prompt,
            user_message=user_message,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    @retry(
        retry=retry_if_exception_type(Exception),
        stop=stop_after_attempt(settings.agent_max_retries),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        reraise=True,
    )
    def _call_llm_with_retry(self, system_prompt: str, user_message: str, **kwargs: Any) -> str:
        return self._call_llm(system_prompt, user_message, **kwargs)

    def _log_mlflow_step(
        self,
        run_id: str,
        step_name: str,
        inputs: dict,
        outputs: dict,
        metrics: Optional[dict] = None,
    ) -> None:
        """Log a single agent reasoning step to MLflow."""
        if not settings.mlflow_enabled or mlflow is None:
            return
        try:
            with mlflow.start_run(run_id=run_id, nested=True):
                mlflow.log_params({
                    f"{step_name}.agent": self.name,
                    f"{step_name}.input_len": len(str(inputs)),
                })
                if metrics:
                    mlflow.log_metrics({f"{step_name}.{k}": v for k, v in metrics.items()})
                mlflow.log_dict(inputs, f"{step_name}_inputs.json")
                mlflow.log_dict(outputs, f"{step_name}_outputs.json")
        except Exception as e:
            logger.warning("MLflow logging failed (non-fatal)", error=str(e), step=step_name)

    def _timed_run(self, func, *args, **kwargs) -> tuple[Any, int]:
        """Run a function and return (result, elapsed_ms)."""
        start = time.monotonic()
        result = func(*args, **kwargs)
        elapsed_ms = int((time.monotonic() - start) * 1000)
        return result, elapsed_ms

    @abstractmethod
    def run(self, state: dict) -> dict:
        """Execute the agent. Receives state dict, returns updated state dict."""
        ...
