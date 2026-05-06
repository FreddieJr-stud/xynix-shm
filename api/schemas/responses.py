"""API Response Schemas"""

from datetime import datetime
from typing import Optional, List, Any, Generic, TypeVar
from pydantic import BaseModel, Field

from ..models.sensor import SensorSummary, Classification


T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    """Paginated API response."""
    items: List[T]
    total: int
    page: int
    page_size: int
    total_pages: int


class ClassificationCounts(BaseModel):
    """Count of sensors by classification."""
    healthy: int = 0
    minor: int = 0
    moderate: int = 0
    severe: int = 0
    critical: int = 0


class ZoneHealth(BaseModel):
    """Health metrics for a zone."""
    zone: str
    avg_degradation: float
    max_degradation: float
    min_degradation: float
    sensor_count: int
    active_sensors: int
    classification_counts: ClassificationCounts
    anomaly_count_24h: int = 0
    alert_count_24h: int = 0
    worst_sensor: Optional[SensorSummary] = None
    trend: Optional[str] = None  # "improving", "stable", "degrading"


class ZoneSummary(BaseModel):
    """Brief zone summary."""
    zone: str
    description: Optional[str] = None
    sensor_count: int
    avg_degradation: float
    health_status: str  # "GOOD", "WARNING", "CRITICAL"


class DashboardSummary(BaseModel):
    """Dashboard overview statistics."""
    total_sensors: int
    active_sensors: int
    offline_sensors: int
    total_structures: int

    fleet_avg_degradation: float
    fleet_health_distribution: ClassificationCounts

    zones: List[ZoneSummary]

    alerts_24h: int
    unacknowledged_alerts: int
    critical_alerts: int

    anomalies_24h: int
    readings_24h: int

    last_updated: datetime


class StructureDetail(BaseModel):
    """Detailed structure information."""
    structure_id: str
    structure_type: str
    zone: str
    name: Optional[str] = None
    description: Optional[str] = None
    build_year: Optional[int] = None
    last_inspection: Optional[datetime] = None
    length_m: Optional[float] = None
    material: Optional[str] = None
    risk_rating: Optional[str] = None
    lat: Optional[float] = None
    lon: Optional[float] = None

    # Associated sensors
    sensors: List[SensorSummary] = []
    sensor_count: int = 0

    # Health metrics
    avg_degradation: Optional[float] = None
    max_degradation: Optional[float] = None
    health_status: Optional[str] = None


class HealthCheck(BaseModel):
    """Health check response."""
    status: str
    version: str
    database: str
    timestamp: datetime
