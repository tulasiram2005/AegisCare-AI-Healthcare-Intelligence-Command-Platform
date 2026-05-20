"""
Facility CRUD and search API routes.
"""
from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.db.models import Facility, DesertScore, Anomaly
from app.schemas.facility import (
    FacilityCreate, FacilityRead, FacilityUpdate,
    FacilityListItem, FacilityListResponse,
    DesertScoreRead, AnomalyRead, RegionSummary,
)

router = APIRouter()


@router.get("/", response_model=FacilityListResponse)
async def list_facilities(
    region: Optional[str] = Query(None),
    facility_type: Optional[str] = Query(None),
    min_desert_index: Optional[float] = Query(None, ge=0, le=10),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """List facilities with optional filters."""
    stmt = select(Facility)
    conditions = []
    if region:
        conditions.append(Facility.address_region.ilike(f"%{region}%"))
    if facility_type:
        conditions.append(Facility.facility_type == facility_type)
    if conditions:
        stmt = stmt.where(and_(*conditions))

    total_stmt = select(func.count()).select_from(stmt.subquery())
    total = await db.scalar(total_stmt) or 0

    offset = (page - 1) * page_size
    stmt = stmt.offset(offset).limit(page_size).order_by(Facility.name)
    result = await db.execute(stmt)
    facilities = result.scalars().all()

    return FacilityListResponse(
        items=[FacilityListItem.model_validate(f) for f in facilities],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{facility_id}", response_model=FacilityRead)
async def get_facility(facility_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    facility = await db.get(Facility, facility_id)
    if not facility:
        raise HTTPException(status_code=404, detail="Facility not found")
    return FacilityRead.model_validate(facility)


@router.post("/", response_model=FacilityRead, status_code=201)
async def create_facility(data: FacilityCreate, db: AsyncSession = Depends(get_db)):
    facility = Facility(**data.model_dump())
    db.add(facility)
    await db.commit()
    await db.refresh(facility)
    return FacilityRead.model_validate(facility)


@router.patch("/{facility_id}", response_model=FacilityRead)
async def update_facility(
    facility_id: uuid.UUID, data: FacilityUpdate, db: AsyncSession = Depends(get_db)
):
    facility = await db.get(Facility, facility_id)
    if not facility:
        raise HTTPException(status_code=404, detail="Facility not found")
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(facility, field, value)
    await db.commit()
    await db.refresh(facility)
    return FacilityRead.model_validate(facility)


@router.get("/{facility_id}/anomalies", response_model=list[AnomalyRead])
async def get_facility_anomalies(facility_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    stmt = select(Anomaly).where(Anomaly.facility_id == facility_id).order_by(Anomaly.detected_at.desc())
    result = await db.execute(stmt)
    return [AnomalyRead.model_validate(a) for a in result.scalars()]


@router.get("/{facility_id}/desert-score", response_model=list[DesertScoreRead])
async def get_desert_scores(facility_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    stmt = select(DesertScore).where(DesertScore.facility_id == facility_id).order_by(DesertScore.computed_at.desc())
    result = await db.execute(stmt)
    return [DesertScoreRead.model_validate(d) for d in result.scalars()]
