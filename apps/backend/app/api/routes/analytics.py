"""
Analytics API — regional summaries, desert scores, anomaly feeds,
specialty distribution, and geospatial data for the frontend map.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.db.models import Facility, DesertScore, Anomaly, IDPResult
from app.schemas.facility import (
    AnomalyRead, DesertScoreRead, RegionSummary,
)

router = APIRouter()


@router.get("/regions", response_model=list[RegionSummary])
async def region_summaries(db: AsyncSession = Depends(get_db)):
    """Aggregate healthcare metrics per region."""
    stmt = (
        select(
            Facility.address_region.label("region"),
            func.count(Facility.id).label("facility_count"),
            func.sum(Facility.capacity_beds).label("total_beds"),
            func.sum(Facility.number_doctors).label("total_doctors"),
        )
        .where(Facility.address_region.isnot(None))
        .group_by(Facility.address_region)
        .order_by(desc("facility_count"))
    )
    result = await db.execute(stmt)
    rows = result.all()

    summaries = []
    for row in rows:
        # Get desert index for region
        desert_stmt = (
            select(func.avg(DesertScore.overall_desert_index))
            .where(DesertScore.region == row.region)
        )
        desert_idx = await db.scalar(desert_stmt)

        # Get anomaly count
        anomaly_stmt = (
            select(func.count(Anomaly.id))
            .join(Facility)
            .where(Facility.address_region == row.region)
        )
        anomaly_count = await db.scalar(anomaly_stmt) or 0

        summaries.append(RegionSummary(
            region=row.region,
            facility_count=row.facility_count or 0,
            total_beds=row.total_beds,
            total_doctors=row.total_doctors,
            desert_index=round(float(desert_idx), 2) if desert_idx else None,
            anomaly_count=anomaly_count,
        ))

    return summaries


@router.get("/deserts", response_model=list[DesertScoreRead])
async def medical_deserts(
    min_index: float = Query(0.0, ge=0, le=10),
    region: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """List medical desert scores, ordered by severity."""
    stmt = (
        select(DesertScore)
        .where(DesertScore.overall_desert_index >= min_index)
        .order_by(desc(DesertScore.overall_desert_index))
        .limit(limit)
    )
    if region:
        stmt = stmt.where(DesertScore.region.ilike(f"%{region}%"))
    result = await db.execute(stmt)
    return [DesertScoreRead.model_validate(d) for d in result.scalars()]


@router.get("/anomalies", response_model=list[AnomalyRead])
async def anomaly_feed(
    severity: Optional[str] = Query(None),
    reviewed: Optional[bool] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """Live anomaly feed from validation agents."""
    stmt = (
        select(Anomaly, Facility.name.label("facility_name"))
        .join(Facility)
        .order_by(desc(Anomaly.detected_at))
        .limit(limit)
    )
    if severity:
        stmt = stmt.where(Anomaly.severity == severity)
    if reviewed is not None:
        stmt = stmt.where(Anomaly.reviewed == reviewed)

    result = await db.execute(stmt)
    rows = result.all()
    output = []
    for row in rows:
        anomaly = row[0]
        fname = row[1]
        a = AnomalyRead.model_validate(anomaly)
        a.facility_name = fname
        output.append(a)
    return output


@router.get("/geo-facilities")
async def geo_facilities(
    region: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """GeoJSON-compatible facility points for the map layer."""
    stmt = select(
        Facility.id, Facility.name, Facility.facility_type,
        Facility.address_region, Facility.address_city,
        Facility.latitude, Facility.longitude,
        Facility.capacity_beds, Facility.number_doctors,
    ).where(
        Facility.latitude.isnot(None),
        Facility.longitude.isnot(None),
    )
    if region:
        stmt = stmt.where(Facility.address_region.ilike(f"%{region}%"))
    result = await db.execute(stmt)
    rows = result.all()

    features = []
    for row in rows:
        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [row.longitude, row.latitude]},
            "properties": {
                "id": str(row.id),
                "name": row.name,
                "facility_type": row.facility_type,
                "region": row.address_region,
                "city": row.address_city,
                "beds": row.capacity_beds,
                "doctors": row.number_doctors,
            },
        })
    return {"type": "FeatureCollection", "features": features}


@router.get("/specialty-distribution")
async def specialty_distribution(db: AsyncSession = Depends(get_db)):
    """Count facilities by specialty, grouped by region."""
    stmt = select(Facility.address_region, Facility.specialties).where(
        Facility.specialties.isnot(None)
    )
    result = await db.execute(stmt)
    rows = result.all()

    distribution: dict[str, dict[str, int]] = {}
    for row in rows:
        region = row.address_region or "Unknown"
        specialties = row.specialties or []
        if region not in distribution:
            distribution[region] = {}
        for spec in specialties:
            distribution[region][spec] = distribution[region].get(spec, 0) + 1

    return distribution


@router.patch("/anomalies/{anomaly_id}/review")
async def review_anomaly(
    anomaly_id: str,
    outcome: str = Query(..., pattern="^(confirmed|rejected|needs_more_info)$"),
    note: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """Human-in-the-loop: mark an anomaly as reviewed."""
    import uuid
    from datetime import datetime, timezone

    anomaly = await db.get(Anomaly, uuid.UUID(anomaly_id))
    if not anomaly:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Anomaly not found")

    anomaly.reviewed = True
    anomaly.review_outcome = outcome
    anomaly.reviewer_note = note
    anomaly.reviewed_at = datetime.now(timezone.utc)
    await db.commit()
    return {"status": "reviewed", "outcome": outcome}
