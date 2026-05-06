"""Sensor Reading Data Models"""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class RawSignal(BaseModel):
    """Raw acoustic signal data."""
    sample_rate_hz: int = 44100
    duration_ms: int = 500
    peak_amplitude: float
    rms_amplitude: float


class FFTAnalysis(BaseModel):
    """FFT analysis results."""
    dominant_freq_hz: float
    spectral_centroid: float
    spectral_rolloff: float
    frequency_bins: Optional[List[float]] = None


class MLInference(BaseModel):
    """ML inference results."""
    model_version: str
    degradation_pct: float
    confidence: float
    classification: str
    anomaly_detected: bool
    anomaly_score: float


class DeviceStatus(BaseModel):
    """Device health status."""
    battery_pct: int
    solar_charging: bool
    internal_temp_c: float
    firmware_version: str


class SensorReading(BaseModel):
    """Complete sensor reading."""
    time: datetime = Field(..., description="Reading timestamp")
    sensor_id: str = Field(..., description="Sensor identifier")
    zone: str = Field(..., description="Zone")
    structure_id: Optional[str] = None
    lat: Optional[float] = None
    lon: Optional[float] = None
    reading_type: str = "SCHEDULED"

    # Signal data
    peak_amplitude: Optional[float] = None
    rms_amplitude: Optional[float] = None
    dominant_freq_hz: Optional[float] = None
    spectral_centroid: Optional[float] = None

    # ML results
    degradation_pct: float
    confidence: Optional[float] = None
    classification: str
    anomaly_detected: bool = False
    anomaly_score: Optional[float] = None

    # Device status
    battery_pct: Optional[int] = None
    internal_temp_c: Optional[float] = None

    # Computed values
    rolling_avg_1h: Optional[float] = None
    rolling_avg_24h: Optional[float] = None

    class Config:
        from_attributes = True


class ReadingStats(BaseModel):
    """Statistical summary of readings."""
    sensor_id: str
    zone: str
    period_start: datetime
    period_end: datetime
    reading_count: int
    avg_degradation: float
    max_degradation: float
    min_degradation: float
    stddev_degradation: Optional[float] = None
    anomaly_count: int = 0
    avg_battery: Optional[float] = None


class HourlyAggregate(BaseModel):
    """Hourly aggregated data."""
    bucket: datetime
    sensor_id: str
    zone: str
    avg_degradation: float
    max_degradation: float
    min_degradation: Optional[float] = None
    reading_count: int
    anomaly_count: int = 0
    primary_classification: Optional[str] = None

    class Config:
        from_attributes = True
