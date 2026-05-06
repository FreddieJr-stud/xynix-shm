"""
Tests for Stream Processor Module

Comprehensive tests for stream processing including:
- Reading validation
- Rolling statistics
- Anomaly detection
- Zone aggregation
- Alert generation
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

from stream_processor.models import (
    SensorReading,
    ProcessedReading,
    SensorState,
    ZoneHealth,
    Alert,
)
from stream_processor.processors import (
    ReadingProcessor,
    ZoneAggregator,
    validate_reading_json,
    DEGRADATION_SPIKE_THRESHOLD,
    HIGH_ANOMALY_SCORE_THRESHOLD,
    LOW_BATTERY_THRESHOLD,
    CRITICAL_DEGRADATION_THRESHOLD,
)


class TestSensorReadingModel:
    """Tests for SensorReading model parsing."""

    def test_parse_valid_reading(self, sample_reading_json):
        """Test parsing a valid reading."""
        reading = SensorReading.from_json(sample_reading_json)

        assert reading.sensor_id == "SHM-RW-A001"
        assert reading.location.zone == "Zone-A"
        assert reading.ml_inference.degradation_pct == 23.5
        assert reading.ml_inference.classification == "MINOR"

    def test_parse_timestamp(self, sample_reading_json):
        """Test timestamp parsing."""
        reading = SensorReading.from_json(sample_reading_json)

        assert isinstance(reading.timestamp, datetime)
        assert reading.timestamp.year == 2025
        assert reading.timestamp.month == 1
        assert reading.timestamp.day == 15

    def test_parse_nested_objects(self, sample_reading_json):
        """Test nested object parsing."""
        reading = SensorReading.from_json(sample_reading_json)

        assert reading.raw_signal.sample_rate_hz == 44100
        assert reading.fft_analysis.dominant_freq_hz == 847.3
        assert reading.device_status.battery_pct == 78


class TestSensorState:
    """Tests for sensor state management."""

    def test_add_reading(self):
        """Test adding readings to rolling windows."""
        state = SensorState(sensor_id="TEST-001", zone="Zone-A")

        # Add some readings
        for i in range(10):
            state.add_reading(10 + i, datetime.utcnow())

        assert len(state.readings_1h) == 4  # maxlen=4
        assert len(state.readings_24h) == 10
        assert state.last_degradation == 19

    def test_rolling_avg_1h(self):
        """Test 1-hour rolling average calculation."""
        state = SensorState(sensor_id="TEST-001", zone="Zone-A")

        state.add_reading(10, datetime.utcnow())
        state.add_reading(20, datetime.utcnow())
        state.add_reading(30, datetime.utcnow())
        state.add_reading(40, datetime.utcnow())

        avg = state.get_rolling_avg_1h()
        assert avg == 25.0  # (10+20+30+40)/4

    def test_rolling_avg_24h(self):
        """Test 24-hour rolling average calculation."""
        state = SensorState(sensor_id="TEST-001", zone="Zone-A")

        for i in range(10):
            state.add_reading(i * 10, datetime.utcnow())

        avg = state.get_rolling_avg_24h()
        assert avg == 45.0  # (0+10+20+30+40+50+60+70+80+90)/10

    def test_stddev_calculation(self):
        """Test standard deviation calculation."""
        state = SensorState(sensor_id="TEST-001", zone="Zone-A")

        # Add identical readings - stddev should be 0
        for _ in range(5):
            state.add_reading(50, datetime.utcnow())

        stddev = state.get_stddev()
        assert stddev == 0.0

    def test_empty_state_returns_none(self):
        """Test empty state returns None for stats."""
        state = SensorState(sensor_id="TEST-001", zone="Zone-A")

        assert state.get_rolling_avg_1h() is None
        assert state.get_rolling_avg_24h() is None
        assert state.get_stddev() is None


class TestValidateReading:
    """Tests for reading validation."""

    def test_valid_reading(self, sample_reading_json):
        """Test validation passes for valid reading."""
        is_valid, error = validate_reading_json(sample_reading_json)
        assert is_valid is True
        assert error is None

    def test_missing_sensor_id(self, sample_reading_json):
        """Test validation fails without sensor_id."""
        del sample_reading_json["sensor_id"]
        is_valid, error = validate_reading_json(sample_reading_json)

        assert is_valid is False
        assert "sensor_id" in error

    def test_missing_location(self, sample_reading_json):
        """Test validation fails without location."""
        del sample_reading_json["location"]
        is_valid, error = validate_reading_json(sample_reading_json)

        assert is_valid is False
        assert "location" in error

    def test_missing_ml_inference(self, sample_reading_json):
        """Test validation fails without ml_inference."""
        del sample_reading_json["ml_inference"]
        is_valid, error = validate_reading_json(sample_reading_json)

        assert is_valid is False
        assert "ml_inference" in error

    def test_invalid_degradation_range(self, sample_reading_json):
        """Test validation fails for out-of-range degradation."""
        sample_reading_json["ml_inference"]["degradation_pct"] = 150
        is_valid, error = validate_reading_json(sample_reading_json)

        assert is_valid is False
        assert "degradation_pct" in error


class TestReadingProcessor:
    """Tests for reading processor."""

    def test_process_creates_state(self, sample_reading_json):
        """Test processing creates sensor state."""
        processor = ReadingProcessor()
        reading = SensorReading.from_json(sample_reading_json)

        processed, alerts = processor.process(reading)

        assert "SHM-RW-A001" in processor.sensor_states
        assert processed is not None

    def test_process_returns_processed_reading(self, sample_reading_json):
        """Test processing returns ProcessedReading."""
        processor = ReadingProcessor()
        reading = SensorReading.from_json(sample_reading_json)

        processed, alerts = processor.process(reading)

        assert isinstance(processed, ProcessedReading)
        assert processed.reading == reading

    def test_degradation_spike_alert(self, sample_reading_json):
        """Test alert generated for degradation spike."""
        processor = ReadingProcessor()

        # First, establish a baseline with low degradation
        sample_reading_json["ml_inference"]["degradation_pct"] = 20
        for _ in range(10):
            reading = SensorReading.from_json(sample_reading_json)
            processor.process(reading)

        # Now spike the degradation
        sample_reading_json["ml_inference"]["degradation_pct"] = 50  # +30 spike
        reading = SensorReading.from_json(sample_reading_json)
        processed, alerts = processor.process(reading)

        spike_alerts = [a for a in alerts if a.alert_type == "DEGRADATION_SPIKE"]
        assert len(spike_alerts) > 0

    def test_high_anomaly_score_alert(self, sample_reading_json):
        """Test alert generated for high anomaly score."""
        processor = ReadingProcessor()

        sample_reading_json["ml_inference"]["anomaly_score"] = 0.85
        reading = SensorReading.from_json(sample_reading_json)
        processed, alerts = processor.process(reading)

        anomaly_alerts = [a for a in alerts if a.alert_type == "HIGH_ANOMALY_SCORE"]
        assert len(anomaly_alerts) == 1

    def test_low_battery_alert(self, sample_reading_json):
        """Test alert generated for low battery."""
        processor = ReadingProcessor()

        sample_reading_json["device_status"]["battery_pct"] = 5
        reading = SensorReading.from_json(sample_reading_json)
        processed, alerts = processor.process(reading)

        battery_alerts = [a for a in alerts if a.alert_type == "LOW_BATTERY"]
        assert len(battery_alerts) == 1

    def test_critical_degradation_alert(self, sample_reading_json):
        """Test alert generated for critical degradation."""
        processor = ReadingProcessor()

        sample_reading_json["ml_inference"]["degradation_pct"] = 80
        sample_reading_json["ml_inference"]["classification"] = "CRITICAL"
        reading = SensorReading.from_json(sample_reading_json)
        processed, alerts = processor.process(reading)

        critical_alerts = [a for a in alerts if a.alert_type == "CRITICAL_DEGRADATION"]
        assert len(critical_alerts) == 1

    def test_no_alert_for_normal_reading(self, sample_reading_json):
        """Test no alerts for normal reading."""
        processor = ReadingProcessor()
        reading = SensorReading.from_json(sample_reading_json)

        processed, alerts = processor.process(reading)

        # First reading might not trigger spike alert (no baseline yet)
        # but shouldn't trigger other alerts either
        assert not any(a.alert_type == "LOW_BATTERY" for a in alerts)
        assert not any(a.alert_type == "CRITICAL_DEGRADATION" for a in alerts)


class TestZoneAggregator:
    """Tests for zone aggregation."""

    def test_add_reading(self, sample_reading_json):
        """Test adding reading to aggregator."""
        aggregator = ZoneAggregator()
        reading = SensorReading.from_json(sample_reading_json)
        processed = ProcessedReading(reading=reading)

        aggregator.add_reading(processed)

        assert len(aggregator.zone_readings["Zone-A"]) == 1

    def test_should_aggregate(self, sample_reading_json):
        """Test aggregation triggering."""
        aggregator = ZoneAggregator(aggregation_interval_sec=10)

        # Add enough readings
        for i in range(10):
            reading = SensorReading.from_json(sample_reading_json)
            reading.sensor_id = f"SENSOR-{i}"
            processed = ProcessedReading(reading=reading)
            aggregator.add_reading(processed)

        assert aggregator.should_aggregate("Zone-A") is True

    def test_aggregate_calculates_stats(self, sample_reading_json):
        """Test aggregation calculates correct statistics."""
        aggregator = ZoneAggregator()

        # Add readings with known degradation values
        for i, deg in enumerate([10, 20, 30, 40, 50]):
            sample_reading_json["ml_inference"]["degradation_pct"] = deg
            sample_reading_json["sensor_id"] = f"SENSOR-{i}"
            reading = SensorReading.from_json(sample_reading_json)
            processed = ProcessedReading(reading=reading)
            aggregator.add_reading(processed)

        health = aggregator.aggregate("Zone-A")

        assert health is not None
        assert health.avg_degradation == 30.0
        assert health.max_degradation == 50.0
        assert health.min_degradation == 10.0

    def test_aggregate_counts_classifications(self, sample_reading_json):
        """Test aggregation counts classifications."""
        aggregator = ZoneAggregator()

        classifications = ["HEALTHY", "HEALTHY", "MINOR", "MODERATE", "CRITICAL"]
        for i, cls in enumerate(classifications):
            sample_reading_json["ml_inference"]["classification"] = cls
            sample_reading_json["sensor_id"] = f"SENSOR-{i}"
            reading = SensorReading.from_json(sample_reading_json)
            processed = ProcessedReading(reading=reading)
            aggregator.add_reading(processed)

        health = aggregator.aggregate("Zone-A")

        assert health.healthy_count == 2
        assert health.minor_count == 1
        assert health.moderate_count == 1
        assert health.critical_count == 1

    def test_aggregate_finds_worst_sensor(self, sample_reading_json):
        """Test aggregation identifies worst sensor."""
        aggregator = ZoneAggregator()

        for i, deg in enumerate([10, 80, 30]):  # 80 is the worst
            sample_reading_json["ml_inference"]["degradation_pct"] = deg
            sample_reading_json["sensor_id"] = f"SENSOR-{i}"
            reading = SensorReading.from_json(sample_reading_json)
            processed = ProcessedReading(reading=reading)
            aggregator.add_reading(processed)

        health = aggregator.aggregate("Zone-A")

        assert health.worst_sensor_id == "SENSOR-1"
        assert health.worst_sensor_degradation == 80

    def test_aggregate_clears_buffer(self, sample_reading_json):
        """Test aggregation clears the zone buffer."""
        aggregator = ZoneAggregator()

        reading = SensorReading.from_json(sample_reading_json)
        processed = ProcessedReading(reading=reading)
        aggregator.add_reading(processed)

        aggregator.aggregate("Zone-A")

        assert len(aggregator.zone_readings["Zone-A"]) == 0


class TestAlert:
    """Tests for Alert model."""

    def test_alert_to_dict(self, sample_alert_json):
        """Test alert serialization."""
        alert = Alert(
            alert_type=sample_alert_json["alert_type"],
            severity=sample_alert_json["severity"],
            sensor_id=sample_alert_json["sensor_id"],
            zone=sample_alert_json["zone"],
            structure_id=sample_alert_json["structure_id"],
            title=sample_alert_json["title"],
            message=sample_alert_json["message"],
            timestamp=datetime.utcnow(),
            reading_time=datetime.utcnow(),
            threshold_value=sample_alert_json["threshold_value"],
            actual_value=sample_alert_json["actual_value"],
        )

        data = alert.to_dict()

        assert data["alert_type"] == "DEGRADATION_SPIKE"
        assert data["severity"] == "WARNING"
        assert "timestamp" in data

    def test_alert_to_json(self, sample_alert_json):
        """Test alert JSON serialization."""
        alert = Alert(
            alert_type="TEST",
            severity="INFO",
            sensor_id="TEST-001",
            zone="Zone-A",
            structure_id="STRUCT-001",
            title="Test Alert",
            message="Test message",
            timestamp=datetime.utcnow(),
            reading_time=datetime.utcnow(),
        )

        json_str = alert.to_json()

        assert isinstance(json_str, str)
        assert "TEST-001" in json_str
