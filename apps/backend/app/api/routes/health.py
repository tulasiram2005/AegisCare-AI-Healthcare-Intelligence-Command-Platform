"""Health check endpoints."""
from fastapi import APIRouter
from app.db.database import check_db_health
from app.core.config import settings

router = APIRouter()

@router.get("/health")
async def health():
    db_ok = await check_db_health()
    return {
        "status": "ok" if db_ok else "degraded",
        "version": settings.app_version,
        "db": "connected" if db_ok else "disconnected",
    }

@router.get("/")
async def root():
    return {"message": "Healthcare Intelligence Platform API", "version": settings.app_version, "docs": "/docs"}
