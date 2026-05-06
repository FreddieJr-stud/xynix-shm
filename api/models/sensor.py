"""Sensor Data Models"""

from datetime import datetime, date
from typing import Optional
from enum import Enum
from pydantic import BaseModel, Field


class SensorStatus(str, Enum):
    """Sensor operational status."""
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    MAINTENANCE = "MAINTENANCE"
    OFFLINE = "OFFLINE"


class Classification(str, Enum):
    """Structural health classification."""
    HEALTHY = "HEALTHY"
    MINOR = "MINOR"
    MODERATE = "MODERATE"
    SEVERE = "SEVERE"
    CRITICAL = "CRITICAL"
    UNKNOWN = "UNKNOWN"


class Location(BaseModel):
    """Geographic location."""
    lat: float = Field(..., description="Latitude")
    lon: float = Field(..., description="Longitude")
    zone: str = Field(..., description="Zone identifier")
    structure_id: Optional[str] = Field(None, description="Associated structure ID")
    structure_type: Optional[str] = Field(None, description="Type of structure")


class Sensor(BaseModel):
    """Sensor device information."""
    sensor_id: str = Field(..., description="Unique sensor identifier")
    zone: str = Field(..., description="Zone where sensor is deployed")
    structure_id: Optional[str] = Field(None, description="Associated structure")
    structure_type: Optional[str] = Field(None, description="Type of structure")
    name: Optional[str] = Field(None, description="Human-readable name")
    description: Optional[str] = Field(None, description="Description")
    lat: float = Field(..., description="Latitude")
    lon: float = Field(..., description="Longitude")
    install_date: Optional[date] = Field(None, description="Installation date")
    last_calibration: Optional[date] = Field(None, description="Last calibration date")
    firmware_version: Optional[str] = Field(None, description="Current firmware")
    status: SensorStatus = Field(default=SensorStatus.ACTIVE)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class SensorWithHealth(Sensor):
    """Sensor with current health status."""
    latest_reading_time: Optional[datetime] = None
    current_degradation: Optional[float] = None
    current_classification: Optional[Classification] = None
    battery_pct: Optional[int] = None
    anomaly_detected: Optional[bool] = None


class SensorSummary(BaseModel):
    """Brief sensor summary for list views."""
    sensor_id: str
    zone: str
    lat: float
    lon: float
    status: SensorStatus
    current_degradation: Optional[float] = None
    current_classification: Optional[Classification] = None
    latest_reading_time: Optional[datetime] = None
