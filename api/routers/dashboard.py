"""
Dashboard API Router

Endpoints for dashboard summary and structure data.
"""

from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
import asyncpg

from ..dependencies import get_db
from ..schemas.responses import (
    DashboardSummary,
    StructureDetail,
    ZoneSummary,
    ClassificationCounts,
)
from ..models.sensor import SensorSummary

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


ZONE_DESCRIPTIONS = {
    "Zone-A": "BGC/Makati section - Newer infrastructure",
    "Zone-B": "Mandaluyong section - Mixed age infrastructure",
    "Zone-C": "Manila/Quiapo section - Older infrastructure",
}


@router.get("/summary", response_model=DashboardSummary)
async def get_dashboard_summary(
    db: asyncpg.Connection = Depends(get_db),
):
    """
    Get dashboard overview statistics.

    Returns fleet-wide health metrics, zone summaries, and alert counts.
    """
    now = datetime.utcnow()

    # Get sensor counts
    sensor_stats = await db.fetchrow(
        """
        SELECT
            COUNT(*) as total_sensors,
            SUM(CASE WHEN status = 'ACTIVE' THEN 1 ELSE 0 END) as active_sensors,
            SUM(CASE WHEN status = 'OFFLINE' THEN 1 ELSE 0 END) as offline_sensors
        FROM sensors
        """
    )

    # Get structure count
    structure_count = await db.fetchval("SELECT COUNT(*) FROM structures")

    # Get fleet health from recent readings
    health_stats = await db.fetchrow(
        """
        WITH latest_readings AS (
            SELECT DISTINCT ON (sensor_id)
                sensor_id,
                degradation_pct,
                classification
            FROM sensor_readings
            WHERE time > NOW() - INTERVAL '2 hours'
            ORDER BY sensor_id, time DESC
        )
        SELECT
            AVG(degradation_pct) as avg_degradation,
            SUM(CASE WHEN classification = 'HEALTHY' THEN 1 ELSE 0 END) as healthy,
            SUM(CASE WHEN classification = 'MINOR' THEN 1 ELSE 0 END) as minor,
            SUM(CASE WHEN classification = 'MODERATE' THEN 1 ELSE 0 END) as moderate,
            SUM(CASE WHEN classification = 'SEVERE' THEN 1 ELSE 0 END) as severe,
            SUM(CASE WHEN classification = 'CRITICAL' THEN 1 ELSE 0 END) as critical
        FROM latest_readings
        """
    )

    # Get zone summaries
    zone_stats = await db.fetch(
        """
        WITH latest_readings AS (
            SELECT DISTINCT ON (sensor_id)
                sensor_id,
                zone,
                degradation_pct
            FROM sensor_readings
            WHERE time > NOW() - INTERVAL '2 hours'
            ORDER BY sensor_id, time DESC
        )
        SELECT
            zone,
            COUNT(*) as sensor_count,
            AVG(degradation_pct) as avg_degradation
        FROM latest_readings
        GROUP BY zone
        ORDER BY zone
        """
    )

    zones = []
    for row in zone_stats:
        avg_deg = row["avg_degradation"] or 0
        if avg_deg < 20:
            status = "GOOD"
        elif avg_deg < 40:
            status = "WARNING"
        else:
            status = "CRITICAL"

        zones.append(ZoneSummary(
            zone=row["zone"],
            description=ZONE_DESCRIPTIONS.get(row["zone"]),
            sensor_count=row["sensor_count"],
            avg_degradation=round(avg_deg, 2),
            health_status=status,
        ))

    # Get alert counts
    alert_stats = await db.fetchrow(
        """
        SELECT
            COUNT(*) as alerts_24h,
            SUM(CASE WHEN acknowledged = FALSE THEN 1 ELSE 0 END) as unacknowledged,
            SUM(CASE WHEN severity = 'CRITICAL' THEN 1 ELSE 0 END) as critical
        FROM alerts
        WHERE time > NOW() - INTERVAL '24 hours'
        """
    )

    # Get anomaly count
    anomaly_count = await db.fetchval(
        """
        SELECT COUNT(*) FROM sensor_readings
        WHERE time > NOW() - INTERVAL '24 hours'
          AND anomaly_detected = TRUE
        """
    )

    # Get reading count
    reading_count = await db.fetchval(
        """
        SELECT COUNT(*) FROM sensor_readings
        WHERE time > NOW() - INTERVAL '24 hours'
        """
    )

    return DashboardSummary(
        total_sensors=sensor_stats["total_sensors"] or 0,
        active_sensors=sensor_stats["active_sensors"] or 0,
        offline_sensors=sensor_stats["offline_sensors"] or 0,
        total_structures=structure_count or 0,
        fleet_avg_degradation=round(health_stats["avg_degradation"] or 0, 2),
        fleet_health_distribution=ClassificationCounts(
            healthy=health_stats["healthy"] or 0,
            minor=health_stats["minor"] or 0,
            moderate=health_stats["moderate"] or 0,
            severe=health_stats["severe"] or 0,
            critical=health_stats["critical"] or 0,
        ),
        zones=zones,
        alerts_24h=alert_stats["alerts_24h"] or 0,
        unacknowledged_alerts=alert_stats["unacknowledged"] or 0,
        critical_alerts=alert_stats["critical"] or 0,
        anomalies_24h=anomaly_count or 0,
        readings_24h=reading_count or 0,
        last_updated=now,
    )


@router.get("/structures/{structure_id}", response_model=StructureDetail)
async def get_structure(
    structure_id: str,
    db: asyncpg.Connection = Depends(get_db),
):
    """
    Get detailed information for a structure.

    Includes associated sensors and health metrics.
    """
    # Get structure info
    structure_row = await db.fetchrow(
        "SELECT * FROM structures WHERE structure_id = $1",
        structure_id,
    )

    if not structure_row:
        raise HTTPException(status_code=404, detail=f"Structure {structure_id} not found")

    # Get associated sensors with health
    sensor_rows = await db.fetch(
        """
        WITH latest_readings AS (
            SELECT DISTINCT ON (sensor_id)
                sensor_id,
                time as latest_reading_time,
                degradation_pct,
                classification
            FROM sensor_readings
            ORDER BY sensor_id, time DESC
        )
        SELECT
            s.sensor_id,
            s.zone,
            s.lat,
            s.lon,
            s.status,
            lr.degradation_pct as current_degradation,
            lr.classification as current_classification,
            lr.latest_reading_time
        FROM sensors s
        LEFT JOIN latest_readings lr ON s.sensor_id = lr.sensor_id
        WHERE s.structure_id = $1
        ORDER BY s.sensor_id
        """,
        structure_id,
    )

    sensors = [
        SensorSummary(
            sensor_id=row["sensor_id"],
            zone=row["zone"],
            lat=row["lat"],
            lon=row["lon"],
            status=row["status"],
            current_degradation=row["current_degradation"],
            current_classification=row["current_classification"],
            latest_reading_time=row["latest_reading_time"],
        )
        for row in sensor_rows
    ]

    # Calculate health metrics
    degradations = [s.current_degradation for s in sensors if s.current_degradation is not None]
    avg_deg = sum(degradations) / len(degradations) if degradations else None
    max_deg = max(degradations) if degradations else None

    if avg_deg is not None:
        if avg_deg < 20:
            health_status = "GOOD"
        elif avg_deg < 40:
            health_status = "WARNING"
        else:
            health_status = "CRITICAL"
    else:
        health_status = "UNKNOWN"

    return StructureDetail(
        structure_id=structure_row["structure_id"],
        structure_type=structure_row["structure_type"],
        zone=structure_row["zone"],
        name=structure_row.get("name"),
        description=structure_row.get("description"),
        build_year=structure_row.get("build_year"),
        last_inspection=structure_row.get("last_inspection"),
        length_m=structure_row.get("length_m"),
        material=structure_row.get("material"),
        risk_rating=structure_row.get("risk_rating"),
        lat=structure_row.get("lat"),
        lon=structure_row.get("lon"),
        sensors=sensors,
        sensor_count=len(sensors),
        avg_degradation=round(avg_deg, 2) if avg_deg else None,
        max_degradation=round(max_deg, 2) if max_deg else None,
        health_status=health_status,
    )


@router.get("/structures", response_model=List[StructureDetail])
async def list_structures(
    zone: Optional[str] = Query(None, description="Filter by zone"),
    db: asyncpg.Connection = Depends(get_db),
):
    """
    List all structures with sensor counts.
    """
    query = """
        SELECT
            s.*,
            COUNT(se.sensor_id) as sensor_count
        FROM structures s
        LEFT JOIN sensors se ON s.structure_id = se.structure_id
    """

    params = []
    if zone:
        query += " WHERE s.zone = $1"
        params.append(zone)

    query += " GROUP BY s.structure_id ORDER BY s.zone, s.structure_id"

    rows = await db.fetch(query, *params)

    return [
        StructureDetail(
            structure_id=row["structure_id"],
            structure_type=row["structure_type"],
            zone=row["zone"],
            name=row.get("name"),
            description=row.get("description"),
            build_year=row.get("build_year"),
            last_inspection=row.get("last_inspection"),
            length_m=row.get("length_m"),
            material=row.get("material"),
            risk_rating=row.get("risk_rating"),
            lat=row.get("lat"),
            lon=row.get("lon"),
            sensor_count=row["sensor_count"],
        )
        for row in rows
    ]
