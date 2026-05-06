"""
Pytest Configuration and Fixtures

Provides shared test fixtures and configuration for all tests.
"""

import json
import pytest
from datetime import datetime, date, timedelta
from typing import Dict, Any
from unittest.mock import MagicMock, AsyncMock


# ============================================================================
# Sample Data Fixtures
# ============================================================================

@pytest.fixture
def sample_sensor_config():
    """Sample sensor configuration."""
    from sensor_simulator.sensor import SensorConfig
    return SensorConfig(
        sensor_id="SHM-RW-A001",
        zone="Zone-A",
        structure_id="PASIG-RW-A001",
        lat=14.5512,
        lon=121.0522,
        firmware_version="1.4.2",
        ml_model_version="v2.3.1",
        install_date=date(2024, 1, 15),
        last_calibration=date(2025, 12, 1),
    )


@pytest.fixture
def sample_zone_config():
    """Sample zone configuration."""
    from sensor_simulator.locations import ZoneConfig
    return ZoneConfig(
        name="Zone-A",
        description="BGC/Makati section - Newer infrastructure",
        center_lat=14.5547,
        center_lon=121.0509,
        coordinate_spread=0.010,
        degradation_baseline=10.0,
        degradation_variance=5.0,
        structure_prefix="PASIG-RW-A",
    )


@pytest.fixture
def sample_reading_json() -> Dict[str, Any]:
    """Sample sensor reading as JSON."""
    return {
        "sensor_id": "SHM-RW-A001",
        "location": {
            "lat": 14.5512,
            "lon": 121.0522,
            "zone": "Zone-A",
            "structure_type": "river_wall",
            "structure_id": "PASIG-RW-A001",
        },
        "timestamp": "2025-01-15T14:32:17.123Z",
        "reading_type": "SCHEDULED",
        "raw_signal": {
            "sample_rate_hz": 44100,
            "duration_ms": 500,
            "peak_amplitude": 0.73,
            "rms_amplitude": 0.42,
        },
        "fft_analysis": {
            "dominant_freq_hz": 847.3,
            "frequency_bins": [0.12, 0.34, 0.67, 0.89] * 8,
            "spectral_centroid": 1250.5,
            "spectral_rolloff": 3200.0,
        },
        "ml_inference": {
            "model_version": "v2.3.1",
            "degradation_pct": 23.5,
            "confidence": 0.87,
            "classification": "MINOR",
            "anomaly_detected": False,
            "anomaly_score": 0.12,
        },
        "device_status": {
            "battery_pct": 78,
            "solar_charging": True,
            "internal_temp_c": 34.2,
            "firmware_version": "1.4.2",
            "last_calibration": "2025-12-01",
        },
    }


@pytest.fixture
def sample_alert_json() -> Dict[str, Any]:
    """Sample alert as JSON."""
    return {
        "alert_type": "DEGRADATION_SPIKE",
        "severity": "WARNING",
        "sensor_id": "SHM-RW-A001",
        "zone": "Zone-A",
        "structure_id": "PASIG-RW-A001",
        "title": "Degradation Spike Detected",
        "message": "Sensor SHM-RW-A001 shows 12.5 point increase above 24-hour average",
        "timestamp": "2025-01-15T14:32:17.123Z",
        "reading_time": "2025-01-15T14:30:00.000Z",
        "threshold_value": 10.0,
        "actual_value": 12.5,
    }


# ============================================================================
# Mock Fixtures
# ============================================================================

@pytest.fixture
def mock_mqtt_client():
    """Mock MQTT client."""
    client = MagicMock()
    client.is_connected.return_value = True
    client.publish.return_value = MagicMock(rc=0)
    return client


@pytest.fixture
def mock_kafka_consumer():
    """Mock Kafka consumer."""
    consumer = MagicMock()
    consumer.__iter__ = MagicMock(return_value=iter([]))
    return consumer


@pytest.fixture
def mock_kafka_producer():
    """Mock Kafka producer."""
    producer = MagicMock()
    producer.send.return_value = MagicMock()
    return producer


@pytest.fixture
def mock_db_connection():
    """Mock async database connection."""
    conn = AsyncMock()
    conn.fetch.return_value = []
    conn.fetchrow.return_value = None
    conn.fetchval.return_value = 0
    return conn


# ============================================================================
# Helper Functions
# ============================================================================

def make_reading_with_degradation(base_reading: Dict, degradation: float) -> Dict:
    """Create a reading with specific degradation value."""
    reading = json.loads(json.dumps(base_reading))
    reading["ml_inference"]["degradation_pct"] = degradation

    # Update classification based on degradation
    if degradation < 15:
        classification = "HEALTHY"
    elif degradation < 30:
        classification = "MINOR"
    elif degradation < 50:
        classification = "MODERATE"
    elif degradation < 75:
        classification = "SEVERE"
    else:
        classification = "CRITICAL"

    reading["ml_inference"]["classification"] = classification
    return reading


def make_reading_with_anomaly(base_reading: Dict, anomaly_score: float = 0.8) -> Dict:
    """Create a reading with an anomaly."""
    reading = json.loads(json.dumps(base_reading))
    reading["ml_inference"]["anomaly_detected"] = True
    reading["ml_inference"]["anomaly_score"] = anomaly_score
    return reading
