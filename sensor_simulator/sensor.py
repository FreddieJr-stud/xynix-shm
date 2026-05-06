"""
Sensor Simulation Module

Simulates individual ESP32-based structural health monitoring sensors.
Each sensor maintains its own state including battery, degradation trends,
and generates realistic reading data based on acoustic analysis patterns.
"""

import json
import random
import math
from dataclasses import dataclass, field
from datetime import datetime, date
from typing import Dict, Any, Optional, List
import logging
import numpy as np

from .locations import get_zone_config, ZoneConfig

logger = logging.getLogger(__name__)


@dataclass
class SensorState:
    """Mutable state of a sensor device."""
    battery_pct: float = 100.0
    solar_charging: bool = True
    internal_temp_c: float = 30.0
    is_online: bool = True
    offline_until: Optional[datetime] = None
    readings_count: int = 0
    current_degradation: float = 0.0
    degradation_trend: float = 0.0  # Rate of degradation increase per reading
    last_reading_time: Optional[datetime] = None


@dataclass
class SensorConfig:
    """Configuration for a sensor device."""
    sensor_id: str
    zone: str
    structure_id: str
    lat: float
    lon: float
    firmware_version: str = "1.4.2"
    ml_model_version: str = "v2.3.1"
    install_date: date = field(default_factory=date.today)
    last_calibration: date = field(default_factory=date.today)


# Classification thresholds
CLASSIFICATIONS = {
    "HEALTHY": (0, 15),
    "MINOR": (15, 30),
    "MODERATE": (30, 50),
    "SEVERE": (50, 75),
    "CRITICAL": (75, 100),
}


def get_classification(degradation_pct: float) -> str:
    """Get classification label based on degradation percentage."""
    for label, (min_val, max_val) in CLASSIFICATIONS.items():
        if min_val <= degradation_pct < max_val:
            return label
    return "CRITICAL" if degradation_pct >= 75 else "HEALTHY"


class Sensor:
    """
    Simulates an ESP32-based structural health monitoring sensor.

    Features:
    - Realistic acoustic signal generation
    - FFT analysis simulation
    - ML inference results
    - Battery and device status simulation
    - Gradual degradation trends
    - Anomaly injection
    """

    def __init__(
        self,
        config: SensorConfig,
        zone_config: Optional[ZoneConfig] = None,
        initial_battery: Optional[float] = None,
        initial_degradation: Optional[float] = None,
    ):
        """
        Initialize a sensor.

        Args:
            config: Sensor configuration
            zone_config: Zone-specific configuration
            initial_battery: Starting battery percentage
            initial_degradation: Starting degradation percentage
        """
        self.config = config
        self.zone_config = zone_config or get_zone_config(config.zone)

        # Initialize state
        self.state = SensorState()

        # Set initial battery
        if initial_battery is not None:
            self.state.battery_pct = initial_battery
        else:
            self.state.battery_pct = random.uniform(60, 100)

        # Set initial degradation based on zone
        if initial_degradation is not None:
            self.state.current_degradation = initial_degradation
        elif self.zone_config:
            base = self.zone_config.degradation_baseline
            variance = self.zone_config.degradation_variance
            self.state.current_degradation = max(0, min(100,
                random.gauss(base, variance / 2)
            ))
        else:
            self.state.current_degradation = random.uniform(5, 25)

        # Set degradation trend (aging effect)
        # Older infrastructure degrades faster
        if self.zone_config:
            if self.zone_config.name == "Zone-C":
                self.state.degradation_trend = random.uniform(0.01, 0.05)
            elif self.zone_config.name == "Zone-B":
                self.state.degradation_trend = random.uniform(0.005, 0.02)
            else:
                self.state.degradation_trend = random.uniform(0.001, 0.01)

        # Set initial temperature based on time of day
        hour = datetime.now().hour
        if 10 <= hour <= 16:  # Daytime
            self.state.internal_temp_c = random.uniform(32, 42)
        else:
            self.state.internal_temp_c = random.uniform(26, 34)

        # Solar charging based on time
        self.state.solar_charging = 6 <= hour <= 18

    def update_state(self, weather_factor: float = 1.0) -> None:
        """
        Update sensor state for the next reading cycle.

        Args:
            weather_factor: Weather-based degradation multiplier
        """
        # Check if sensor should come back online
        if not self.state.is_online and self.state.offline_until:
            if datetime.utcnow() >= self.state.offline_until:
                self.state.is_online = True
                self.state.offline_until = None
                logger.info(f"Sensor {self.config.sensor_id} back online")

        if not self.state.is_online:
            return

        # Update battery
        self._update_battery()

        # Update temperature
        self._update_temperature()

        # Update degradation (with weather effect)
        self._update_degradation(weather_factor)

        # Random failure simulation
        self._check_for_failure()

    def _update_battery(self) -> None:
        """Update battery state."""
        # Drain battery
        drain = random.uniform(0.08, 0.15)
        self.state.battery_pct -= drain

        # Solar charging
        hour = datetime.now().hour
        if 6 <= hour <= 18:
            self.state.solar_charging = random.random() > 0.3  # 70% chance during day
            if self.state.solar_charging:
                charge = random.uniform(0.3, 0.7)
                self.state.battery_pct = min(100, self.state.battery_pct + charge)
        else:
            self.state.solar_charging = False

        # Ensure bounds
        self.state.battery_pct = max(0, min(100, self.state.battery_pct))

        # Battery death triggers offline
        if self.state.battery_pct < 5:
            self.state.is_online = False
            # Will come back when battery recovers (next day)
            self.state.offline_until = datetime.utcnow().replace(hour=8, minute=0)
            logger.warning(f"Sensor {self.config.sensor_id} offline due to low battery")

    def _update_temperature(self) -> None:
        """Update internal temperature."""
        hour = datetime.now().hour

        # Base temperature varies by time of day
        if 10 <= hour <= 16:
            target_temp = random.uniform(34, 42)
        elif 6 <= hour <= 10 or 16 <= hour <= 20:
            target_temp = random.uniform(30, 36)
        else:
            target_temp = random.uniform(26, 32)

        # Gradual change towards target
        diff = target_temp - self.state.internal_temp_c
        self.state.internal_temp_c += diff * 0.3 + random.uniform(-1, 1)

    def _update_degradation(self, weather_factor: float) -> None:
        """Update degradation state."""
        # Apply trend (aging)
        self.state.current_degradation += self.state.degradation_trend

        # Apply weather effect temporarily (doesn't permanently increase)
        # Weather effect is applied at reading time, not stored

        # Small random variation
        variation = random.gauss(0, 0.5)
        self.state.current_degradation += variation

        # Ensure bounds
        self.state.current_degradation = max(0, min(100, self.state.current_degradation))

    def _check_for_failure(self) -> None:
        """Check for random sensor failures."""
        # 1% chance of temporary failure
        if random.random() < 0.01:
            # Offline for 1-6 readings
            offline_duration = random.randint(1, 6) * 15  # minutes
            self.state.is_online = False
            self.state.offline_until = datetime.utcnow()
            from datetime import timedelta
            self.state.offline_until += timedelta(minutes=offline_duration)
            logger.warning(f"Sensor {self.config.sensor_id} temporary failure, back at {self.state.offline_until}")

    def generate_reading(
        self,
        weather_factor: float = 1.0,
        force_anomaly: bool = False,
        reading_type: str = "SCHEDULED"
    ) -> Optional[Dict[str, Any]]:
        """
        Generate a sensor reading.

        Args:
            weather_factor: Weather-based degradation multiplier
            force_anomaly: Force an anomaly in this reading
            reading_type: Type of reading (SCHEDULED, MANUAL, TRIGGERED)

        Returns:
            Dictionary with sensor reading data, or None if sensor is offline
        """
        if not self.state.is_online:
            return None

        self.state.readings_count += 1
        self.state.last_reading_time = datetime.utcnow()

        # Apply weather factor to degradation for this reading
        effective_degradation = min(100, self.state.current_degradation * weather_factor)

        # Generate signal characteristics
        raw_signal = self._generate_raw_signal(effective_degradation)
        fft_analysis = self._generate_fft_analysis(effective_degradation)

        # Determine if this is an anomaly
        is_anomaly = force_anomaly or self._check_anomaly(effective_degradation)
        anomaly_score = self._calculate_anomaly_score(effective_degradation, is_anomaly)

        # Generate ML inference results
        ml_inference = self._generate_ml_inference(
            effective_degradation,
            is_anomaly,
            anomaly_score
        )

        # Build reading message
        reading = {
            "sensor_id": self.config.sensor_id,
            "location": {
                "lat": self.config.lat,
                "lon": self.config.lon,
                "zone": self.config.zone,
                "structure_type": "river_wall",
                "structure_id": self.config.structure_id,
            },
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "reading_type": reading_type,
            "raw_signal": raw_signal,
            "fft_analysis": fft_analysis,
            "ml_inference": ml_inference,
            "device_status": {
                "battery_pct": round(self.state.battery_pct),
                "solar_charging": self.state.solar_charging,
                "internal_temp_c": round(self.state.internal_temp_c, 1),
                "firmware_version": self.config.firmware_version,
                "last_calibration": self.config.last_calibration.isoformat(),
            },
        }

        return reading

    def _generate_raw_signal(self, degradation: float) -> Dict[str, Any]:
        """Generate raw acoustic signal characteristics."""
        # Degraded structures have lower amplitude responses
        base_amplitude = 0.8 - (degradation / 100) * 0.3

        peak_amplitude = base_amplitude + random.uniform(-0.1, 0.15)
        rms_amplitude = peak_amplitude * random.uniform(0.5, 0.7)

        return {
            "sample_rate_hz": 44100,
            "duration_ms": 500,
            "peak_amplitude": round(max(0.1, min(1.0, peak_amplitude)), 3),
            "rms_amplitude": round(max(0.05, min(0.8, rms_amplitude)), 3),
        }

    def _generate_fft_analysis(self, degradation: float) -> Dict[str, Any]:
        """Generate FFT analysis results."""
        # Healthy structures have higher dominant frequencies
        # Degraded structures shift to lower frequencies
        base_freq = 1000  # Hz
        freq_shift = 1.0 - (degradation / 100) * 0.4  # Up to 40% shift down

        dominant_freq = base_freq * freq_shift + random.uniform(-50, 50)

        # Generate 32 frequency bins with realistic distribution
        frequency_bins = self._generate_frequency_bins(degradation)

        # Spectral characteristics
        spectral_centroid = 1250 * freq_shift + random.uniform(-100, 100)
        spectral_rolloff = 3200 * freq_shift + random.uniform(-200, 200)

        return {
            "dominant_freq_hz": round(max(400, dominant_freq), 1),
            "frequency_bins": frequency_bins,
            "spectral_centroid": round(max(500, spectral_centroid), 1),
            "spectral_rolloff": round(max(1500, spectral_rolloff), 1),
        }

    def _generate_frequency_bins(self, degradation: float) -> List[float]:
        """Generate realistic FFT frequency bin magnitudes."""
        bins = []
        num_bins = 32

        # Create a peak around the dominant frequency region
        peak_bin = int(num_bins * 0.3 * (1 - degradation / 200))  # Peak shifts with degradation
        peak_width = 4 + int(degradation / 20)  # Broader peaks for degraded structures

        for i in range(num_bins):
            # Gaussian-like distribution around peak
            distance = abs(i - peak_bin)
            magnitude = math.exp(-0.5 * (distance / peak_width) ** 2)

            # Add noise
            magnitude += random.uniform(0, 0.2)

            # Normalize
            magnitude = max(0.01, min(0.99, magnitude))
            bins.append(round(magnitude, 2))

        return bins

    def _check_anomaly(self, degradation: float) -> bool:
        """Check if this reading should be an anomaly."""
        # Higher degradation = higher anomaly chance
        base_rate = 0.02  # 2% base rate
        degradation_bonus = (degradation / 100) * 0.05  # Up to 5% more

        return random.random() < (base_rate + degradation_bonus)

    def _calculate_anomaly_score(self, degradation: float, is_anomaly: bool) -> float:
        """Calculate anomaly score for the reading."""
        if is_anomaly:
            # High anomaly score
            return round(random.uniform(0.7, 0.95), 2)
        else:
            # Normal variation based on degradation
            base = degradation / 100 * 0.3
            return round(max(0, min(0.6, base + random.uniform(-0.1, 0.15))), 2)

    def _generate_ml_inference(
        self,
        degradation: float,
        is_anomaly: bool,
        anomaly_score: float
    ) -> Dict[str, Any]:
        """Generate ML inference results."""
        # Add some noise to the reported degradation
        reported_degradation = degradation + random.gauss(0, 2)
        reported_degradation = max(0, min(100, reported_degradation))

        # Confidence decreases with higher anomaly scores
        base_confidence = 0.9 - anomaly_score * 0.2
        confidence = base_confidence + random.uniform(-0.05, 0.05)
        confidence = max(0.5, min(0.98, confidence))

        return {
            "model_version": self.config.ml_model_version,
            "degradation_pct": round(reported_degradation, 1),
            "confidence": round(confidence, 2),
            "classification": get_classification(reported_degradation),
            "anomaly_detected": is_anomaly,
            "anomaly_score": anomaly_score,
        }

    def to_json(self) -> str:
        """Serialize sensor reading to JSON string."""
        reading = self.generate_reading()
        if reading:
            return json.dumps(reading)
        return ""

    @property
    def is_online(self) -> bool:
        """Check if sensor is online."""
        return self.state.is_online

    @property
    def sensor_id(self) -> str:
        """Get sensor ID."""
        return self.config.sensor_id

    @property
    def zone(self) -> str:
        """Get sensor zone."""
        return self.config.zone
