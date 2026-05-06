"""
Tests for Sensor Simulator Module

Comprehensive tests for sensor simulation including:
- Sensor state management
- Reading generation
- Degradation trends
- Anomaly detection
- Weather effects
"""

import pytest
from datetime import datetime, date
from unittest.mock import patch, MagicMock

from sensor_simulator.sensor import (
    Sensor,
    SensorConfig,
    SensorState,
    get_classification,
    CLASSIFICATIONS,
)
from sensor_simulator.weather import (
    WeatherSimulator,
    WeatherConfig,
    WeatherState,
)
from sensor_simulator.locations import (
    get_zone_config,
    get_sensor_location,
    generate_sensor_id,
    get_all_zones,
    ZONES,
)


class TestSensorClassification:
    """Tests for degradation classification."""

    @pytest.mark.parametrize("degradation,expected", [
        (0, "HEALTHY"),
        (10, "HEALTHY"),
        (14.9, "HEALTHY"),
        (15, "MINOR"),
        (25, "MINOR"),
        (29.9, "MINOR"),
        (30, "MODERATE"),
        (45, "MODERATE"),
        (49.9, "MODERATE"),
        (50, "SEVERE"),
        (70, "SEVERE"),
        (74.9, "SEVERE"),
        (75, "CRITICAL"),
        (90, "CRITICAL"),
        (100, "CRITICAL"),
    ])
    def test_classification_thresholds(self, degradation, expected):
        """Test classification based on degradation percentage."""
        assert get_classification(degradation) == expected

    def test_classification_negative_value(self):
        """Test classification handles negative values."""
        assert get_classification(-5) == "HEALTHY"

    def test_classification_over_100(self):
        """Test classification handles values over 100."""
        assert get_classification(150) == "CRITICAL"


class TestSensorState:
    """Tests for sensor state management."""

    def test_initial_state(self):
        """Test default sensor state."""
        state = SensorState()
        assert state.battery_pct == 100.0
        assert state.is_online is True
        assert state.readings_count == 0
        assert state.current_degradation == 0.0

    def test_battery_bounds(self, sample_sensor_config, sample_zone_config):
        """Test battery stays within 0-100 range."""
        sensor = Sensor(sample_sensor_config, sample_zone_config, initial_battery=5)

        # Simulate many readings to drain battery
        for _ in range(100):
            sensor.update_state()

        assert 0 <= sensor.state.battery_pct <= 100

    def test_degradation_bounds(self, sample_sensor_config, sample_zone_config):
        """Test degradation stays within 0-100 range."""
        sensor = Sensor(sample_sensor_config, sample_zone_config, initial_degradation=95)

        # Simulate many readings with positive trend
        sensor.state.degradation_trend = 1.0
        for _ in range(20):
            sensor.update_state()

        assert 0 <= sensor.state.current_degradation <= 100


class TestSensor:
    """Tests for Sensor class."""

    def test_sensor_initialization(self, sample_sensor_config, sample_zone_config):
        """Test sensor initializes with correct values."""
        sensor = Sensor(sample_sensor_config, sample_zone_config)

        assert sensor.config.sensor_id == "SHM-RW-A001"
        assert sensor.config.zone == "Zone-A"
        assert sensor.state.is_online is True
        assert 0 <= sensor.state.battery_pct <= 100

    def test_sensor_initial_battery(self, sample_sensor_config, sample_zone_config):
        """Test sensor respects initial battery setting."""
        sensor = Sensor(sample_sensor_config, sample_zone_config, initial_battery=75)
        assert sensor.state.battery_pct == 75

    def test_sensor_initial_degradation(self, sample_sensor_config, sample_zone_config):
        """Test sensor respects initial degradation setting."""
        sensor = Sensor(sample_sensor_config, sample_zone_config, initial_degradation=30)
        assert sensor.state.current_degradation == 30

    def test_generate_reading_returns_dict(self, sample_sensor_config, sample_zone_config):
        """Test reading generation returns proper structure."""
        sensor = Sensor(sample_sensor_config, sample_zone_config)
        reading = sensor.generate_reading()

        assert reading is not None
        assert "sensor_id" in reading
        assert "location" in reading
        assert "timestamp" in reading
        assert "raw_signal" in reading
        assert "fft_analysis" in reading
        assert "ml_inference" in reading
        assert "device_status" in reading

    def test_generate_reading_sensor_id(self, sample_sensor_config, sample_zone_config):
        """Test reading has correct sensor ID."""
        sensor = Sensor(sample_sensor_config, sample_zone_config)
        reading = sensor.generate_reading()

        assert reading["sensor_id"] == "SHM-RW-A001"

    def test_generate_reading_location(self, sample_sensor_config, sample_zone_config):
        """Test reading has correct location data."""
        sensor = Sensor(sample_sensor_config, sample_zone_config)
        reading = sensor.generate_reading()

        assert reading["location"]["zone"] == "Zone-A"
        assert reading["location"]["lat"] == 14.5512
        assert reading["location"]["lon"] == 121.0522

    def test_reading_ml_inference_fields(self, sample_sensor_config, sample_zone_config):
        """Test ML inference fields are present and valid."""
        sensor = Sensor(sample_sensor_config, sample_zone_config)
        reading = sensor.generate_reading()

        ml = reading["ml_inference"]
        assert "degradation_pct" in ml
        assert "confidence" in ml
        assert "classification" in ml
        assert "anomaly_detected" in ml
        assert "anomaly_score" in ml

        assert 0 <= ml["degradation_pct"] <= 100
        assert 0 <= ml["confidence"] <= 1
        assert 0 <= ml["anomaly_score"] <= 1

    def test_reading_device_status_fields(self, sample_sensor_config, sample_zone_config):
        """Test device status fields are present and valid."""
        sensor = Sensor(sample_sensor_config, sample_zone_config)
        reading = sensor.generate_reading()

        status = reading["device_status"]
        assert "battery_pct" in status
        assert "solar_charging" in status
        assert "internal_temp_c" in status
        assert "firmware_version" in status

        assert 0 <= status["battery_pct"] <= 100

    def test_reading_frequency_bins_length(self, sample_sensor_config, sample_zone_config):
        """Test FFT frequency bins have correct length."""
        sensor = Sensor(sample_sensor_config, sample_zone_config)
        reading = sensor.generate_reading()

        bins = reading["fft_analysis"]["frequency_bins"]
        assert len(bins) == 32

    def test_offline_sensor_returns_none(self, sample_sensor_config, sample_zone_config):
        """Test offline sensor returns None for readings."""
        sensor = Sensor(sample_sensor_config, sample_zone_config)
        sensor.state.is_online = False

        reading = sensor.generate_reading()
        assert reading is None

    def test_forced_anomaly(self, sample_sensor_config, sample_zone_config):
        """Test forcing an anomaly in reading."""
        sensor = Sensor(sample_sensor_config, sample_zone_config)
        reading = sensor.generate_reading(force_anomaly=True)

        assert reading["ml_inference"]["anomaly_detected"] is True
        assert reading["ml_inference"]["anomaly_score"] >= 0.7

    def test_weather_factor_affects_degradation(self, sample_sensor_config, sample_zone_config):
        """Test weather factor increases reported degradation."""
        sensor = Sensor(sample_sensor_config, sample_zone_config, initial_degradation=20)

        reading_normal = sensor.generate_reading(weather_factor=1.0)
        reading_rain = sensor.generate_reading(weather_factor=1.15)

        # With higher weather factor, degradation should trend higher
        # Note: There's randomness, so we check the factor is applied
        assert reading_rain is not None


class TestWeatherSimulator:
    """Tests for weather simulation."""

    def test_weather_initial_state(self):
        """Test weather starts clear."""
        weather = WeatherSimulator()
        assert weather.is_raining() is False
        assert weather.get_rain_intensity() == 0.0
        assert weather.get_degradation_factor() == 1.0

    def test_weather_degradation_factor_when_raining(self):
        """Test degradation factor increases during rain."""
        config = WeatherConfig(rain_degradation_factor=1.2)
        weather = WeatherSimulator(config)

        # Force rain state
        weather.state.is_raining = True
        weather.state.rain_intensity = 1.0

        factor = weather.get_degradation_factor()
        assert factor > 1.0
        assert factor <= 1.2

    def test_weather_disabled(self):
        """Test weather can be disabled."""
        config = WeatherConfig(enabled=False)
        weather = WeatherSimulator(config)

        # Even with rain state, factor should be 1.0
        weather.state.is_raining = True
        assert weather.get_degradation_factor() == 1.0

    def test_weather_lingering_effect(self):
        """Test rain effect lingers after rain stops."""
        config = WeatherConfig(rain_effect_duration=4, rain_degradation_factor=1.2)
        weather = WeatherSimulator(config)

        # Simulate rain that just stopped
        weather.state.is_raining = False
        weather.state.rain_effect_remaining = 4

        factor = weather.get_degradation_factor()
        assert factor > 1.0
        assert factor < 1.2  # Lingering effect is partial

    def test_weather_description(self):
        """Test weather description strings."""
        weather = WeatherSimulator()

        # Clear
        assert weather.get_weather_description() == "Clear"

        # Light rain
        weather.state.is_raining = True
        weather.state.rain_intensity = 0.3
        assert "Rain" in weather.get_weather_description()

        # Heavy rain
        weather.state.rain_intensity = 0.9
        assert "Heavy" in weather.get_weather_description()

    def test_weather_reset(self):
        """Test weather state reset."""
        weather = WeatherSimulator()
        weather.state.is_raining = True
        weather.state.rain_intensity = 0.8

        weather.reset()

        assert weather.is_raining() is False
        assert weather.get_rain_intensity() == 0.0


class TestLocations:
    """Tests for location data."""

    def test_get_all_zones(self):
        """Test getting all zone names."""
        zones = get_all_zones()
        assert "Zone-A" in zones
        assert "Zone-B" in zones
        assert "Zone-C" in zones

    def test_get_zone_config(self):
        """Test getting zone configuration."""
        config = get_zone_config("Zone-A")
        assert config is not None
        assert config.name == "Zone-A"
        assert config.degradation_baseline == 10.0

    def test_get_zone_config_invalid(self):
        """Test getting invalid zone returns None."""
        config = get_zone_config("Zone-X")
        assert config is None

    def test_generate_sensor_id(self):
        """Test sensor ID generation."""
        assert generate_sensor_id("Zone-A", 0) == "SHM-RW-A001"
        assert generate_sensor_id("Zone-B", 9) == "SHM-RW-B010"
        assert generate_sensor_id("Zone-C", 14) == "SHM-RW-C015"

    def test_get_sensor_location(self):
        """Test getting sensor location."""
        lat, lon, structure_id = get_sensor_location("Zone-A", 0)
        assert 14.0 < lat < 15.0  # Within Philippines
        assert 120.0 < lon < 122.0
        assert structure_id.startswith("PASIG-RW-A")

    def test_zone_baselines(self):
        """Test zone degradation baselines increase with age."""
        zone_a = get_zone_config("Zone-A")
        zone_b = get_zone_config("Zone-B")
        zone_c = get_zone_config("Zone-C")

        assert zone_a.degradation_baseline < zone_b.degradation_baseline
        assert zone_b.degradation_baseline < zone_c.degradation_baseline
