"""Celery application for background agent tasks and ingestion jobs."""
from celery import Celery
from app.core.config import settings

celery_app = Celery(
    "healthcare_intel",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.tasks.ingestion", "app.tasks.agent_tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_routes={
        "app.tasks.ingestion.*": {"queue": "ingestion"},
        "app.tasks.agent_tasks.*": {"queue": "agents"},
    },
    task_acks_late=True,
    worker_prefetch_multiplier=1,
)
