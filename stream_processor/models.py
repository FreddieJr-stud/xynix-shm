"""
Data Models for Stream Processing

Defines the data structures used for sensor readings and processing state.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List, Dict, Any
from collections import deque
import json


@dataclass
class Location:
    """Geographic location of a sensor."""
    lat: float
    lon: float
    zone: str
    structure_type: str
    structure_id: str


@dataclass
class RawSignal:
    """Raw acoustic signal characteristics."""
    sample_rate_hz: int
    duration_ms: int
    peak_amplitude: float
    rms_amplitude: float


@dataclass
class FFTAnalysis:
    """FFT analysis results."""
    dominant_freq_hz: float
    frequency_bins: List[float]
    spectral_centroid: float
    spectral_rolloff: float


@dataclass
class MLInference:
    """ML model inference results."""
    model_version: str
    degradation_pct: float
    confidence: float
    classification: str
    anomaly_detected: bool
    anomaly_score: float


@dataclass
class DeviceStatus:
    """Device health status."""
    battery_pct: int
    solar_charging: bool
    internal_temp_c: float
    firmware_version: str
    last_calibration: str


@dataclass
class SensorReading:
    """Complete sensor reading from MQTT/Kafka."""
    sensor_id: str
    location: Location
    timestamp: datetime
    reading_type: str
    raw_signal: RawSignal
    fft_analysis: FFTAnalysis
    ml_inference: MLInference
    device_status: DeviceStatus

    @classmethod
    def from_json(cls, data: Dict[str, Any]) -> "SensorReading":
        """Parse a sensor reading from JSON data."""
        # Parse timestamp
        timestamp_str = data.get("timestamp", "")
        if timestamp_str.endswith("Z"):
            timestamp_str = timestamp_str[:-1] + "+00:00"
        timestamp = datetime.fromisoformat(timestamp_str)

        # Parse nested objects
        loc_data = data.get("location", {})
        location = Location(
            lat=loc_data.get("lat", 0),
            lon=loc_data.get("lon", 0),
            zone=loc_data.get("zone", ""),
            structure_type=loc_data.get("structure_type", ""),
            structure_id=loc_data.get("structure_id", ""),
        )

        raw_data = data.get("raw_signal", {})
        raw_signal = RawSignal(
            sample_rate_hz=raw_data.get("sample_rate_hz", 44100),
            duration_ms=raw_data.get("duration_ms", 500),
            peak_amplitude=raw_data.get("peak_amplitude", 0),
            rms_amplitude=raw_data.get("rms_amplitude", 0),
        )

        fft_data = data.get("fft_analysis", {})
        fft_analysis = FFTAnalysis(
            dominant_freq_hz=fft_data.get("dominant_freq_hz", 0),
            frequency_bins=fft_data.get("frequency_bins", []),
            spectral_centroid=fft_data.get("spectral_centroid", 0),
            spectral_rolloff=fft_data.get("spectral_rolloff", 0),
        )

        ml_data = data.get("ml_inference", {})
        ml_inference = MLInference(
            model_version=ml_data.get("model_version", ""),
            degradation_pct=ml_data.get("degradation_pct", 0),
            confidence=ml_data.get("confidence", 0),
            classification=ml_data.get("classification", "UNKNOWN"),
            anomaly_detected=ml_data.get("anomaly_detected", False),
            anomaly_score=ml_data.get("anomaly_score", 0),
        )

        dev_data = data.get("device_status", {})
        device_status = DeviceStatus(
            battery_pct=dev_data.get("battery_pct", 0),
            solar_charging=dev_data.get("solar_charging", False),
            internal_temp_c=dev_data.get("internal_temp_c", 0),
            firmware_version=dev_data.get("firmware_version", ""),
            last_calibration=dev_data.get("last_calibration", ""),
        )

        return cls(
            sensor_id=data.get("sensor_id", ""),
            location=location,
            timestamp=timestamp,
            reading_type=data.get("reading_type", "SCHEDULED"),
            raw_signal=raw_signal,
            fft_analysis=fft_analysis,
            ml_inference=ml_inference,
            device_status=device_status,
        )


@dataclass
class ProcessedReading:
    """Enriched sensor reading with computed statistics."""
    reading: SensorReading
    rolling_avg_1h: Optional[float] = None
    rolling_avg_24h: Optional[float] = None
    rolling_stddev: Optional[float] = None
    degradation_spike: bool = False
    is_alert_triggered: bool = False
    alert_reasons: List[str] = field(default_factory=list)


@dataclass
class SensorState:
    """Rolling state for a sensor."""
    sensor_id: str
    zone: str
    readings_1h: deque = field(default_factory=lambda: deque(maxlen=4))  # 4 readings per hour
    readings_24h: deque = field(default_factory=lambda: deque(maxlen=96))  # 96 readings per day
    last_reading_time: Optional[datetime] = None
    last_degradation: Optional[float] = None

    def add_reading(self, degradation: float, timestamp: datetime) -> None:
        """Add a new reading to the rolling windows."""
        self.readings_1h.append(degradation)
        self.readings_24h.append(degradation)
        self.last_reading_time = timestamp
        self.last_degradation = degradation

    def get_rolling_avg_1h(self) -> Optional[float]:
        """Calculate 1-hour rolling average."""
        if not self.readings_1h:
            return None
        return sum(self.readings_1h) / len(self.readings_1h)

    def get_rolling_avg_24h(self) -> Optional[float]:
        """Calculate 24-hour rolling average."""
        if not self.readings_24h:
            return None
        return sum(self.readings_24h) / len(self.readings_24h)

    def get_stddev(self) -> Optional[float]:
        """Calculate standard deviation of 24-hour readings."""
        if len(self.readings_24h) < 2:
            return None
        import numpy as np
        return float(np.std(list(self.readings_24h)))


@dataclass
class ZoneHealth:
    """Aggregated health metrics for a zone."""
    zone: str
    timestamp: datetime
    avg_degradation: float
    max_degradation: float
    min_degradation: float
    sensor_count: int
    healthy_count: int
    minor_count: int
    moderate_count: int
    severe_count: int
    critical_count: int
    anomaly_count: int
    worst_sensor_id: str
    worst_sensor_degradation: float

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "zone": self.zone,
            "timestamp": self.timestamp.isoformat() + "Z",
            "avg_degradation": round(self.avg_degradation, 2),
            "max_degradation": round(self.max_degradation, 2),
            "min_degradation": round(self.min_degradation, 2),
            "sensor_count": self.sensor_count,
            "classification_counts": {
                "healthy": self.healthy_count,
                "minor": self.minor_count,
                "moderate": self.moderate_count,
                "severe": self.severe_count,
                "critical": self.critical_count,
            },
            "anomaly_count": self.anomaly_count,
            "worst_sensor": {
                "sensor_id": self.worst_sensor_id,
                "degradation_pct": round(self.worst_sensor_degradation, 2),
            },
        }


@dataclass
class Alert:
    """Alert generated by the processor."""
    alert_type: str
    severity: str
    sensor_id: str
    zone: str
    structure_id: str
    title: str
    message: str
    timestamp: datetime
    reading_time: datetime
    threshold_value: Optional[float] = None
    actual_value: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "alert_type": self.alert_type,
            "severity": self.severity,
            "sensor_id": self.sensor_id,
            "zone": self.zone,
            "structure_id": self.structure_id,
            "title": self.title,
            "message": self.message,
            "timestamp": self.timestamp.isoformat() + "Z",
            "reading_time": self.reading_time.isoformat() + "Z",
            "threshold_value": self.threshold_value,
            "actual_value": self.actual_value,
        }

    def to_json(self) -> str:
        """Serialize to JSON string."""
        return json.dumps(self.to_dict())
