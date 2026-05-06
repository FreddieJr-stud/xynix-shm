"""
Alerts API Router

Endpoints for alert management.
"""

from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
import asyncpg

from ..dependencies import get_db
from ..models.alert import Alert, AlertSummary, AlertAcknowledge, AlertStats

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("", response_model=List[AlertSummary])
async def list_alerts(
    status: Optional[str] = Query(None, description="Filter: 'acknowledged', 'unacknowledged', 'all'"),
    severity: Optional[str] = Query(None, description="Filter by severity: INFO, WARNING, CRITICAL"),
    zone: Optional[str] = Query(None, description="Filter by zone"),
    alert_type: Optional[str] = Query(None, description="Filter by alert type"),
    limit: int = Query(50, le=200, description="Maximum alerts to return"),
    db: asyncpg.Connection = Depends(get_db),
):
    """
    List alerts with optional filtering.

    Returns alerts sorted by time (most recent first).
    """
    query = """
        SELECT
            alert_id, time, sensor_id, zone, alert_type,
            severity, title, acknowledged
        FROM alerts
        WHERE 1=1
    """

    params = []
    param_idx = 1

    if status == "acknowledged":
        query += " AND acknowledged = TRUE"
    elif status == "unacknowledged":
        query += " AND acknowledged = FALSE"

    if severity:
        query += f" AND severity = ${param_idx}"
        params.append(severity.upper())
        param_idx += 1

    if zone:
        query += f" AND zone = ${param_idx}"
        params.append(zone)
        param_idx += 1

    if alert_type:
        query += f" AND alert_type = ${param_idx}"
        params.append(alert_type)
        param_idx += 1

    query += f" ORDER BY time DESC LIMIT ${param_idx}"
    params.append(limit)

    rows = await db.fetch(query, *params)

    return [
        AlertSummary(
            alert_id=row["alert_id"],
            time=row["time"],
            sensor_id=row["sensor_id"],
            zone=row["zone"],
            alert_type=row["alert_type"],
            severity=row["severity"],
            title=row["title"],
            acknowledged=row["acknowledged"],
        )
        for row in rows
    ]


@router.get("/stats", response_model=AlertStats)
async def get_alert_stats(
    hours: int = Query(24, description="Hours to look back"),
    db: asyncpg.Connection = Depends(get_db),
):
    """
    Get alert statistics.

    Returns counts by severity and type.
    """
    since = datetime.utcnow() - timedelta(hours=hours)

    # Get counts
    stats_row = await db.fetchrow(
        """
        SELECT
            COUNT(*) as total_count,
            SUM(CASE WHEN acknowledged = FALSE THEN 1 ELSE 0 END) as unacknowledged_count,
            SUM(CASE WHEN severity = 'CRITICAL' THEN 1 ELSE 0 END) as critical_count,
            SUM(CASE WHEN severity = 'WARNING' THEN 1 ELSE 0 END) as warning_count,
            SUM(CASE WHEN severity = 'INFO' THEN 1 ELSE 0 END) as info_count
        FROM alerts
        WHERE time >= $1
        """,
        since,
    )

    # Get counts by type
    type_rows = await db.fetch(
        """
        SELECT alert_type, COUNT(*) as count
        FROM alerts
        WHERE time >= $1
        GROUP BY alert_type
        """,
        since,
    )

    by_type = {row["alert_type"]: row["count"] for row in type_rows}

    return AlertStats(
        total_count=stats_row["total_count"] or 0,
        unacknowledged_count=stats_row["unacknowledged_count"] or 0,
        critical_count=stats_row["critical_count"] or 0,
        warning_count=stats_row["warning_count"] or 0,
        info_count=stats_row["info_count"] or 0,
        by_type=by_type,
    )


@router.get("/{alert_id}", response_model=Alert)
async def get_alert(
    alert_id: int,
    db: asyncpg.Connection = Depends(get_db),
):
    """
    Get detailed information for a specific alert.
    """
    row = await db.fetchrow(
        """
        SELECT * FROM alerts WHERE alert_id = $1
        """,
        alert_id,
    )

    if not row:
        raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found")

    return Alert(**dict(row))


@router.post("/{alert_id}/acknowledge", response_model=Alert)
async def acknowledge_alert(
    alert_id: int,
    body: AlertAcknowledge,
    db: asyncpg.Connection = Depends(get_db),
):
    """
    Acknowledge an alert.

    Marks the alert as acknowledged with the given user.
    """
    # Check if alert exists
    existing = await db.fetchrow(
        "SELECT alert_id, acknowledged FROM alerts WHERE alert_id = $1",
        alert_id,
    )

    if not existing:
        raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found")

    if existing["acknowledged"]:
        raise HTTPException(status_code=400, detail="Alert already acknowledged")

    # Update alert
    row = await db.fetchrow(
        """
        UPDATE alerts
        SET
            acknowledged = TRUE,
            acknowledged_by = $2,
            acknowledged_at = $3
        WHERE alert_id = $1
        RETURNING *
        """,
        alert_id,
        body.acknowledged_by,
        datetime.utcnow(),
    )

    return Alert(**dict(row))


@router.post("/{alert_id}/resolve", response_model=Alert)
async def resolve_alert(
    alert_id: int,
    db: asyncpg.Connection = Depends(get_db),
):
    """
    Mark an alert as resolved.
    """
    row = await db.fetchrow(
        """
        UPDATE alerts
        SET
            resolved = TRUE,
            resolved_at = $2
        WHERE alert_id = $1
        RETURNING *
        """,
        alert_id,
        datetime.utcnow(),
    )

    if not row:
        raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found")

    return Alert(**dict(row))
