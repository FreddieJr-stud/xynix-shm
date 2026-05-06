"""
Zones API Router

Endpoints for zone-level data and health metrics.
"""

from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
import asyncpg

from ..dependencies import get_db
from ..schemas.responses import ZoneHealth, ZoneSummary, ClassificationCounts
from ..models.sensor import SensorSummary

router = APIRouter(prefix="/zones", tags=["zones"])


ZONE_DESCRIPTIONS = {
    "Zone-A": "BGC/Makati section - Newer infrastructure",
    "Zone-B": "Mandaluyong section - Mixed age infrastructure",
    "Zone-C": "Manila/Quiapo section - Older infrastructure",
}


@router.get("", response_model=List[ZoneSummary])
async def list_zones(
    db: asyncpg.Connection = Depends(get_db),
):
    """
    List all zones with health summary.

    Returns a brief overview of each monitoring zone.
    """
    rows = await db.fetch(
        """
        WITH latest_readings AS (
            SELECT DISTINCT ON (sensor_id)
                sensor_id,
                zone,
                degradation_pct,
                classification
            FROM sensor_readings
            WHERE time > NOW() - INTERVAL '1 hour'
            ORDER BY sensor_id, time DESC
        ),
        zone_stats AS (
            SELECT
                zone,
                COUNT(*) as sensor_count,
                AVG(degradation_pct) as avg_degradation,
                MAX(degradation_pct) as max_degradation
            FROM latest_readings
            GROUP BY zone
        )
        SELECT
            zone,
            sensor_count,
            avg_degradation,
            max_degradation
        FROM zone_stats
        ORDER BY zone
        """
    )

    results = []
    for row in rows:
        avg_deg = row["avg_degradation"] or 0
        if avg_deg < 20:
            status = "GOOD"
        elif avg_deg < 40:
            status = "WARNING"
        else:
            status = "CRITICAL"

        results.append(ZoneSummary(
            zone=row["zone"],
            description=ZONE_DESCRIPTIONS.get(row["zone"]),
            sensor_count=row["sensor_count"],
            avg_degradation=round(avg_deg, 2),
            health_status=status,
        ))

    return results


@router.get("/{zone}/health", response_model=ZoneHealth)
async def get_zone_health(
    zone: str,
    db: asyncpg.Connection = Depends(get_db),
):
    """
    Get detailed health metrics for a zone.

    Includes sensor counts, classification distribution, and worst sensor.
    """
    # Get latest readings for zone
    readings = await db.fetch(
        """
        WITH latest_readings AS (
            SELECT DISTINCT ON (sensor_id)
                sensor_id,
                zone,
                lat,
                lon,
                degradation_pct,
                classification,
                anomaly_detected
            FROM sensor_readings
            WHERE zone = $1
              AND time > NOW() - INTERVAL '2 hours'
            ORDER BY sensor_id, time DESC
        )
        SELECT * FROM latest_readings
        """,
        zone,
    )

    if not readings:
        raise HTTPException(status_code=404, detail=f"No recent data for zone {zone}")

    # Calculate stats
    degradations = [r["degradation_pct"] for r in readings]
    classifications = [r["classification"] for r in readings]

    classification_counts = ClassificationCounts(
        healthy=classifications.count("HEALTHY"),
        minor=classifications.count("MINOR"),
        moderate=classifications.count("MODERATE"),
        severe=classifications.count("SEVERE"),
        critical=classifications.count("CRITICAL"),
    )

    # Find worst sensor
    worst_reading = max(readings, key=lambda r: r["degradation_pct"])

    # Get anomaly count from last 24h
    anomaly_count = await db.fetchval(
        """
        SELECT COUNT(*) FROM sensor_readings
        WHERE zone = $1
          AND time > NOW() - INTERVAL '24 hours'
          AND anomaly_detected = TRUE
        """,
        zone,
    )

    # Get alert count from last 24h
    alert_count = await db.fetchval(
        """
        SELECT COUNT(*) FROM alerts
        WHERE zone = $1
          AND time > NOW() - INTERVAL '24 hours'
        """,
        zone,
    )

    # Get active sensor count
    active_sensors = await db.fetchval(
        """
        SELECT COUNT(*) FROM sensors
        WHERE zone = $1 AND status = 'ACTIVE'
        """,
        zone,
    )

    return ZoneHealth(
        zone=zone,
        avg_degradation=round(sum(degradations) / len(degradations), 2),
        max_degradation=round(max(degradations), 2),
        min_degradation=round(min(degradations), 2),
        sensor_count=len(readings),
        active_sensors=active_sensors or len(readings),
        classification_counts=classification_counts,
        anomaly_count_24h=anomaly_count or 0,
        alert_count_24h=alert_count or 0,
        worst_sensor=SensorSummary(
            sensor_id=worst_reading["sensor_id"],
            zone=zone,
            lat=worst_reading["lat"],
            lon=worst_reading["lon"],
            status="ACTIVE",
            current_degradation=worst_reading["degradation_pct"],
            current_classification=worst_reading["classification"],
        ),
    )


@router.get("/{zone}/sensors", response_model=List[SensorSummary])
async def get_zone_sensors(
    zone: str,
    db: asyncpg.Connection = Depends(get_db),
):
    """
    Get all sensors in a zone with current status.
    """
    rows = await db.fetch(
        """
        WITH latest_readings AS (
            SELECT DISTINCT ON (sensor_id)
                sensor_id,
                time as latest_reading_time,
                degradation_pct,
                classification
            FROM sensor_readings
            WHERE zone = $1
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
        WHERE s.zone = $1
        ORDER BY s.sensor_id
        """,
        zone,
    )

    return [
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
        for row in rows
    ]
