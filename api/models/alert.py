"""Alert Data Models"""

from datetime import datetime
from typing import Optional
from enum import Enum
from pydantic import BaseModel, Field


class AlertSeverity(str, Enum):
    """Alert severity levels."""
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class AlertType(str, Enum):
    """Types of alerts."""
    DEGRADATION_SPIKE = "DEGRADATION_SPIKE"
    HIGH_ANOMALY_SCORE = "HIGH_ANOMALY_SCORE"
    LOW_BATTERY = "LOW_BATTERY"
    SENSOR_OFFLINE = "SENSOR_OFFLINE"
    CRITICAL_DEGRADATION = "CRITICAL_DEGRADATION"


class Alert(BaseModel):
    """Alert record."""
    alert_id: int = Field(..., description="Unique alert ID")
    time: datetime = Field(..., description="Alert timestamp")
    sensor_id: Optional[str] = Field(None, description="Related sensor")
    zone: Optional[str] = Field(None, description="Zone")
    structure_id: Optional[str] = Field(None, description="Related structure")
    alert_type: str = Field(..., description="Type of alert")
    severity: str = Field(..., description="Severity level")
    title: str = Field(..., description="Alert title")
    message: Optional[str] = Field(None, description="Detailed message")
    reading_id: Optional[datetime] = Field(None, description="Related reading time")
    threshold_value: Optional[float] = Field(None, description="Threshold that was breached")
    actual_value: Optional[float] = Field(None, description="Actual value observed")
    acknowledged: bool = Field(default=False, description="Whether alert is acknowledged")
    acknowledged_by: Optional[str] = Field(None, description="Who acknowledged")
    acknowledged_at: Optional[datetime] = Field(None, description="When acknowledged")
    resolved: bool = Field(default=False, description="Whether alert is resolved")
    resolved_at: Optional[datetime] = Field(None, description="When resolved")
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class AlertSummary(BaseModel):
    """Brief alert summary."""
    alert_id: int
    time: datetime
    sensor_id: Optional[str]
    zone: Optional[str]
    alert_type: str
    severity: str
    title: str
    acknowledged: bool


class AlertAcknowledge(BaseModel):
    """Request to acknowledge an alert."""
    acknowledged_by: str = Field(..., description="User acknowledging the alert")


class AlertStats(BaseModel):
    """Alert statistics."""
    total_count: int
    unacknowledged_count: int
    critical_count: int
    warning_count: int
    info_count: int
    by_type: dict
