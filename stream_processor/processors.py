"""
Stream Processing Logic

Contains the core processing logic for sensor readings including
validation, enrichment, anomaly detection, and zone aggregation.
"""

import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from collections import defaultdict, deque

from .models import (
    SensorReading,
    ProcessedReading,
    SensorState,
    ZoneHealth,
    Alert,
)
from .state_store import (
    StateStore,
    MemoryStateStore,
    sensor_state_to_dict,
    dict_to_sensor_state,
)

logger = logging.getLogger(__name__)


# Alert thresholds
DEGRADATION_SPIKE_THRESHOLD = 10.0  # Points above 24h average
HIGH_ANOMALY_SCORE_THRESHOLD = 0.7
LOW_BATTERY_THRESHOLD = 10
CRITICAL_DEGRADATION_THRESHOLD = 75
SENSOR_OFFLINE_THRESHOLD_MINUTES = 30


# Severity levels
SEVERITY_INFO = "INFO"
SEVERITY_WARNING = "WARNING"
SEVERITY_CRITICAL = "CRITICAL"


class ReadingProcessor:
    """
    Processes individual sensor readings.

    Responsibilities:
    - Validates incoming readings
    - Computes rolling statistics
    - Detects anomalies and threshold violations
    - Generates alerts when needed
    """

    def __init__(self, state_store: Optional[StateStore] = None):
        """Initialize the processor.

        Args:
            state_store: Optional state store for persisting window state
                         across restarts (Redis recommended, falls back to in-memory).
        """
        self.sensor_states: Dict[str, SensorState] = {}
        self.state_store = state_store or MemoryStateStore()
        self._using_persistent_store = self.state_store.health_check()

    def get_or_create_state(self, sensor_id: str, zone: str) -> SensorState:
        """Get or create state for a sensor, attempting Redis restore."""
        if sensor_id not in self.sensor_states:
            # Attempt to restore from persistent store
            stored = self.state_store.get_state(sensor_id)
            if stored:
                readings_1h, readings_24h, last_time, last_deg, stored_zone = (
                    dict_to_sensor_state(stored)
                )
                state = SensorState(
                    sensor_id=sensor_id,
                    zone=stored_zone or zone,
                )
                # Restore deques
                state.readings_1h.extend(readings_1h)
                state.readings_24h.extend(readings_24h)
                state.last_reading_time = last_time
                state.last_degradation = last_deg
                self.sensor_states[sensor_id] = state
                logger.debug(f"Restored state for {sensor_id} from persistent store")
            else:
                self.sensor_states[sensor_id] = SensorState(
                    sensor_id=sensor_id,
                    zone=zone,
                )
        return self.sensor_states[sensor_id]

    def process(self, reading: SensorReading) -> Tuple[ProcessedReading, List[Alert]]:
        """
        Process a sensor reading.

        Args:
            reading: The raw sensor reading

        Returns:
            Tuple of (processed reading, list of alerts)
        """
        alerts: List[Alert] = []

        # Get sensor state
        state = self.get_or_create_state(
            reading.sensor_id,
            reading.location.zone
        )

        # Calculate rolling statistics before adding new reading
        rolling_avg_1h = state.get_rolling_avg_1h()
        rolling_avg_24h = state.get_rolling_avg_24h()
        rolling_stddev = state.get_stddev()

        # Add reading to state
        state.add_reading(
            reading.ml_inference.degradation_pct,
            reading.timestamp
        )

        # Persist state for restart survival
        self.state_store.set_state(
            reading.sensor_id,
            sensor_state_to_dict(
                list(state.readings_1h),
                list(state.readings_24h),
                state.last_reading_time,
                state.last_degradation,
                state.zone,
            ),
        )

        # Create processed reading
        processed = ProcessedReading(
            reading=reading,
            rolling_avg_1h=rolling_avg_1h,
            rolling_avg_24h=rolling_avg_24h,
            rolling_stddev=rolling_stddev,
        )

        # Check for anomalies and generate alerts
        alerts = self._check_alerts(reading, state, processed)

        return processed, alerts

    def _check_alerts(
        self,
        reading: SensorReading,
        state: SensorState,
        processed: ProcessedReading
    ) -> List[Alert]:
        """Check for alert conditions and generate alerts."""
        alerts: List[Alert] = []
        alert_reasons: List[str] = []

        # Check degradation spike
        if processed.rolling_avg_24h is not None:
            spike = reading.ml_inference.degradation_pct - processed.rolling_avg_24h
            if spike > DEGRADATION_SPIKE_THRESHOLD:
                processed.degradation_spike = True
                alert_reasons.append(f"Degradation spike: +{spike:.1f} points")
                alerts.append(Alert(
                    alert_type="DEGRADATION_SPIKE",
                    severity=SEVERITY_WARNING,
                    sensor_id=reading.sensor_id,
                    zone=reading.location.zone,
                    structure_id=reading.location.structure_id,
                    title=f"Degradation Spike Detected",
                    message=f"Sensor {reading.sensor_id} shows {spike:.1f} point increase "
                            f"above 24-hour average ({processed.rolling_avg_24h:.1f}%)",
                    timestamp=datetime.utcnow(),
                    reading_time=reading.timestamp,
                    threshold_value=DEGRADATION_SPIKE_THRESHOLD,
                    actual_value=spike,
                ))

        # Check high anomaly score
        if reading.ml_inference.anomaly_score > HIGH_ANOMALY_SCORE_THRESHOLD:
            alert_reasons.append(f"High anomaly score: {reading.ml_inference.anomaly_score}")
            alerts.append(Alert(
                alert_type="HIGH_ANOMALY_SCORE",
                severity=SEVERITY_WARNING,
                sensor_id=reading.sensor_id,
                zone=reading.location.zone,
                structure_id=reading.location.structure_id,
                title=f"High Anomaly Score",
                message=f"Sensor {reading.sensor_id} reports anomaly score of "
                        f"{reading.ml_inference.anomaly_score:.2f}",
                timestamp=datetime.utcnow(),
                reading_time=reading.timestamp,
                threshold_value=HIGH_ANOMALY_SCORE_THRESHOLD,
                actual_value=reading.ml_inference.anomaly_score,
            ))

        # Check low battery
        if reading.device_status.battery_pct < LOW_BATTERY_THRESHOLD:
            alert_reasons.append(f"Low battery: {reading.device_status.battery_pct}%")
            alerts.append(Alert(
                alert_type="LOW_BATTERY",
                severity=SEVERITY_INFO,
                sensor_id=reading.sensor_id,
                zone=reading.location.zone,
                structure_id=reading.location.structure_id,
                title=f"Low Battery Warning",
                message=f"Sensor {reading.sensor_id} battery at "
                        f"{reading.device_status.battery_pct}%",
                timestamp=datetime.utcnow(),
                reading_time=reading.timestamp,
                threshold_value=LOW_BATTERY_THRESHOLD,
                actual_value=reading.device_status.battery_pct,
            ))

        # Check critical degradation
        if reading.ml_inference.degradation_pct >= CRITICAL_DEGRADATION_THRESHOLD:
            alert_reasons.append(f"Critical degradation: {reading.ml_inference.degradation_pct}%")
            alerts.append(Alert(
                alert_type="CRITICAL_DEGRADATION",
                severity=SEVERITY_CRITICAL,
                sensor_id=reading.sensor_id,
                zone=reading.location.zone,
                structure_id=reading.location.structure_id,
                title=f"Critical Degradation Level",
                message=f"Sensor {reading.sensor_id} reports critical degradation of "
                        f"{reading.ml_inference.degradation_pct:.1f}% - "
                        f"immediate inspection recommended",
                timestamp=datetime.utcnow(),
                reading_time=reading.timestamp,
                threshold_value=CRITICAL_DEGRADATION_THRESHOLD,
                actual_value=reading.ml_inference.degradation_pct,
            ))

        # Update processed reading
        processed.is_alert_triggered = len(alerts) > 0
        processed.alert_reasons = alert_reasons

        return alerts


class ZoneAggregator:
    """
    Aggregates sensor data at the zone level.

    Computes zone-wide health metrics and identifies problem areas.
    """

    def __init__(self, aggregation_interval_sec: int = 300):
        """
        Initialize the aggregator.

        Args:
            aggregation_interval_sec: Interval between aggregations (default 5 min)
        """
        self.aggregation_interval = timedelta(seconds=aggregation_interval_sec)
        self.last_aggregation: Dict[str, datetime] = {}
        self.zone_readings: Dict[str, List[ProcessedReading]] = defaultdict(list)

    def add_reading(self, processed: ProcessedReading) -> None:
        """Add a processed reading to the aggregation buffer."""
        zone = processed.reading.location.zone
        self.zone_readings[zone].append(processed)

    def should_aggregate(self, zone: str) -> bool:
        """Check if it's time to aggregate for a zone."""
        now = datetime.utcnow()
        last = self.last_aggregation.get(zone)
        if last is None:
            return len(self.zone_readings.get(zone, [])) >= 5  # At least 5 readings
        return (now - last) >= self.aggregation_interval

    def aggregate(self, zone: str) -> Optional[ZoneHealth]:
        """
        Compute zone health metrics.

        Args:
            zone: Zone name to aggregate

        Returns:
            ZoneHealth object if there are readings, None otherwise
        """
        readings = self.zone_readings.get(zone, [])
        if not readings:
            return None

        # Extract degradation values
        degradations = [r.reading.ml_inference.degradation_pct for r in readings]
        classifications = [r.reading.ml_inference.classification for r in readings]

        # Find worst sensor
        worst_idx = degradations.index(max(degradations))
        worst_reading = readings[worst_idx]

        # Count classifications
        classification_counts = {
            "HEALTHY": 0,
            "MINOR": 0,
            "MODERATE": 0,
            "SEVERE": 0,
            "CRITICAL": 0,
        }
        for c in classifications:
            if c in classification_counts:
                classification_counts[c] += 1

        # Count anomalies
        anomaly_count = sum(
            1 for r in readings
            if r.reading.ml_inference.anomaly_detected
        )

        # Unique sensors
        sensor_ids = set(r.reading.sensor_id for r in readings)

        # Create health object
        health = ZoneHealth(
            zone=zone,
            timestamp=datetime.utcnow(),
            avg_degradation=sum(degradations) / len(degradations),
            max_degradation=max(degradations),
            min_degradation=min(degradations),
            sensor_count=len(sensor_ids),
            healthy_count=classification_counts["HEALTHY"],
            minor_count=classification_counts["MINOR"],
            moderate_count=classification_counts["MODERATE"],
            severe_count=classification_counts["SEVERE"],
            critical_count=classification_counts["CRITICAL"],
            anomaly_count=anomaly_count,
            worst_sensor_id=worst_reading.reading.sensor_id,
            worst_sensor_degradation=worst_reading.reading.ml_inference.degradation_pct,
        )

        # Update state
        self.last_aggregation[zone] = datetime.utcnow()
        self.zone_readings[zone] = []  # Clear buffer

        return health

    def aggregate_all(self) -> List[ZoneHealth]:
        """Aggregate all zones that are ready."""
        results = []
        for zone in list(self.zone_readings.keys()):
            if self.should_aggregate(zone):
                health = self.aggregate(zone)
                if health:
                    results.append(health)
        return results


def validate_reading_json(data: Dict) -> Tuple[bool, Optional[str]]:
    """
    Validate a raw reading JSON structure.

    Args:
        data: Parsed JSON data

    Returns:
        Tuple of (is_valid, error_message)
    """
    required_fields = ["sensor_id", "timestamp", "location", "ml_inference"]

    for field in required_fields:
        if field not in data:
            return False, f"Missing required field: {field}"

    # Validate location
    location = data.get("location", {})
    location_fields = ["lat", "lon", "zone"]
    for field in location_fields:
        if field not in location:
            return False, f"Missing location field: {field}"

    # Validate ml_inference
    ml = data.get("ml_inference", {})
    ml_fields = ["degradation_pct", "classification"]
    for field in ml_fields:
        if field not in ml:
            return False, f"Missing ml_inference field: {field}"

    # Validate ranges
    degradation = ml.get("degradation_pct", 0)
    if not (0 <= degradation <= 100):
        return False, f"Invalid degradation_pct: {degradation}"

    return True, None
