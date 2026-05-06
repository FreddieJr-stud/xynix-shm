"""
Sensors API Router

Endpoints for sensor data and readings.
"""

from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
import asyncpg

from ..dependencies import get_db, QueryParams, TimeRangeParams
from ..models.sensor import Sensor, SensorWithHealth, SensorSummary
from ..models.reading import SensorReading, HourlyAggregate
from ..schemas.responses import PaginatedResponse

router = APIRouter(prefix="/sensors", tags=["sensors"])


@router.get("", response_model=List[SensorSummary])
async def list_sensors(
    zone: Optional[str] = Query(None, description="Filter by zone"),
    status: Optional[str] = Query(None, description="Filter by status"),
    classification: Optional[str] = Query(None, description="Filter by current classification"),
    db: asyncpg.Connection = Depends(get_db),
):
    """
    List all sensors with current health status.

    Returns a summary of each sensor including latest readings.
    """
    query = """
        WITH latest_readings AS (
            SELECT DISTINCT ON (sensor_id)
                sensor_id,
                time as latest_reading_time,
                degradation_pct,
                classification,
                battery_pct,
                anomaly_detected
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
        WHERE 1=1
    """

    params = []
    param_idx = 1

    if zone:
        query += f" AND s.zone = ${param_idx}"
        params.append(zone)
        param_idx += 1

    if status:
        query += f" AND s.status = ${param_idx}"
        params.append(status)
        param_idx += 1

    if classification:
        query += f" AND lr.classification = ${param_idx}"
        params.append(classification)
        param_idx += 1

    query += " ORDER BY s.zone, s.sensor_id"

    rows = await db.fetch(query, *params)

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


@router.get("/{sensor_id}", response_model=SensorWithHealth)
async def get_sensor(
    sensor_id: str,
    db: asyncpg.Connection = Depends(get_db),
):
    """
    Get detailed information for a specific sensor.

    Includes current health status and device information.
    """
    # Get sensor info
    sensor_row = await db.fetchrow(
        """
        SELECT * FROM sensors WHERE sensor_id = $1
        """,
        sensor_id,
    )

    if not sensor_row:
        raise HTTPException(status_code=404, detail=f"Sensor {sensor_id} not found")

    # Get latest reading
    reading_row = await db.fetchrow(
        """
        SELECT
            time as latest_reading_time,
            degradation_pct as current_degradation,
            classification as current_classification,
            battery_pct,
            anomaly_detected
        FROM sensor_readings
        WHERE sensor_id = $1
        ORDER BY time DESC
        LIMIT 1
        """,
        sensor_id,
    )

    return SensorWithHealth(
        **dict(sensor_row),
        latest_reading_time=reading_row["latest_reading_time"] if reading_row else None,
        current_degradation=reading_row["current_degradation"] if reading_row else None,
        current_classification=reading_row["current_classification"] if reading_row else None,
        battery_pct=reading_row["battery_pct"] if reading_row else None,
        anomaly_detected=reading_row["anomaly_detected"] if reading_row else None,
    )


@router.get("/{sensor_id}/readings", response_model=List[SensorReading])
async def get_sensor_readings(
    sensor_id: str,
    start: Optional[str] = Query(None, description="Start time (ISO format)"),
    end: Optional[str] = Query(None, description="End time (ISO format)"),
    limit: int = Query(100, le=1000, description="Maximum readings to return"),
    db: asyncpg.Connection = Depends(get_db),
):
    """
    Get historical readings for a sensor.

    Supports time range filtering and pagination.
    """
    # Parse time range
    end_time = datetime.fromisoformat(end) if end else datetime.utcnow()
    start_time = datetime.fromisoformat(start) if start else end_time - timedelta(hours=24)

    rows = await db.fetch(
        """
        SELECT
            time, sensor_id, zone, structure_id, lat, lon, reading_type,
            peak_amplitude, rms_amplitude, dominant_freq_hz, spectral_centroid,
            degradation_pct, confidence, classification,
            anomaly_detected, anomaly_score,
            battery_pct, internal_temp_c,
            rolling_avg_1h, rolling_avg_24h
        FROM sensor_readings
        WHERE sensor_id = $1
          AND time >= $2
          AND time <= $3
        ORDER BY time DESC
        LIMIT $4
        """,
        sensor_id, start_time, end_time, limit,
    )

    return [SensorReading(**dict(row)) for row in rows]


@router.get("/{sensor_id}/hourly", response_model=List[HourlyAggregate])
async def get_sensor_hourly_aggregates(
    sensor_id: str,
    start: Optional[str] = Query(None, description="Start time (ISO format)"),
    end: Optional[str] = Query(None, description="End time (ISO format)"),
    db: asyncpg.Connection = Depends(get_db),
):
    """
    Get hourly aggregated data for a sensor.

    Uses continuous aggregates for efficient queries.
    """
    end_time = datetime.fromisoformat(end) if end else datetime.utcnow()
    start_time = datetime.fromisoformat(start) if start else end_time - timedelta(days=7)

    rows = await db.fetch(
        """
        SELECT
            bucket, sensor_id, zone,
            avg_degradation, max_degradation, min_degradation,
            reading_count, anomaly_count, primary_classification
        FROM sensor_hourly
        WHERE sensor_id = $1
          AND bucket >= $2
          AND bucket <= $3
        ORDER BY bucket DESC
        """,
        sensor_id, start_time, end_time,
    )

    return [HourlyAggregate(**dict(row)) for row in rows]
