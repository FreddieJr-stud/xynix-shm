"""
Sensor Fleet Simulator

Main orchestrator for simulating a fleet of structural health monitoring
sensors publishing data to MQTT.
"""

import os
import sys
import json
import time
import random
import logging
import signal
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional

import yaml
import paho.mqtt.client as mqtt

from .sensor import Sensor, SensorConfig
from .weather import WeatherSimulator, WeatherConfig
from .locations import (
    get_zone_config,
    get_sensor_location,
    generate_sensor_id,
    get_all_zones,
    ZONES,
)

# Configure logging
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


class SimulatorConfig:
    """Configuration loaded from YAML and environment variables."""

    def __init__(self, config_path: str = "/app/config/simulation.yaml"):
        self.config_path = config_path
        self._config: Dict[str, Any] = {}
        self._load_config()

    def _load_config(self) -> None:
        """Load configuration from YAML file."""
        try:
            with open(self.config_path, "r") as f:
                self._config = yaml.safe_load(f)
            logger.info(f"Loaded configuration from {self.config_path}")
        except FileNotFoundError:
            logger.warning(f"Config file not found: {self.config_path}, using defaults")
            self._config = {}

    @property
    def num_sensors(self) -> int:
        return int(os.getenv(
            "SIMULATION_NUM_SENSORS",
            self._config.get("simulation", {}).get("num_sensors", 50)
        ))

    @property
    def publish_interval_sec(self) -> int:
        accelerated = os.getenv("SIMULATION_ACCELERATED", "false").lower() == "true"
        if accelerated:
            return int(os.getenv("SIMULATION_ACCELERATED_INTERVAL", 5))
        return int(self._config.get("simulation", {}).get("publish_interval_sec", 900))

    @property
    def anomaly_rate(self) -> float:
        return float(os.getenv(
            "SIMULATION_ANOMALY_RATE",
            self._config.get("simulation", {}).get("anomaly_rate", 0.02)
        ))

    @property
    def failure_rate(self) -> float:
        return float(self._config.get("simulation", {}).get("sensor_failure_rate", 0.01))

    @property
    def mqtt_host(self) -> str:
        return os.getenv("MQTT_HOST", "mosquitto")

    @property
    def mqtt_port(self) -> int:
        return int(os.getenv("MQTT_PORT", 1883))

    @property
    def mqtt_username(self) -> Optional[str]:
        return os.getenv("MQTT_USERNAME")

    @property
    def mqtt_password(self) -> Optional[str]:
        return os.getenv("MQTT_PASSWORD")

    @property
    def zones(self) -> List[Dict[str, Any]]:
        return self._config.get("zones", [
            {"name": "Zone-A", "num_sensors": 20, "degradation_baseline": 10},
            {"name": "Zone-B", "num_sensors": 15, "degradation_baseline": 25},
            {"name": "Zone-C", "num_sensors": 15, "degradation_baseline": 40},
        ])

    @property
    def weather_config(self) -> WeatherConfig:
        weather = self._config.get("weather", {})
        return WeatherConfig(
            enabled=weather.get("enabled", True),
            rain_probability=weather.get("rain_probability", 0.15),
            rain_degradation_factor=weather.get("rain_degradation_factor", 1.15),
            rain_effect_duration=weather.get("rain_effect_duration", 4),
        )


class SensorFleetSimulator:
    """
    Orchestrates a fleet of simulated structural health monitoring sensors.

    Features:
    - Manages N sensors across multiple zones
    - Handles MQTT connection and publishing
    - Coordinates weather effects
    - Staggered publishing to simulate realistic network patterns
    """

    def __init__(self, config: Optional[SimulatorConfig] = None):
        """
        Initialize the simulator.

        Args:
            config: Simulator configuration
        """
        self.config = config or SimulatorConfig()
        self.sensors: List[Sensor] = []
        self.weather = WeatherSimulator(self.config.weather_config)
        self.mqtt_client: Optional[mqtt.Client] = None
        self._running = False
        self._setup_signal_handlers()

    def _setup_signal_handlers(self) -> None:
        """Setup graceful shutdown handlers."""
        signal.signal(signal.SIGTERM, self._handle_shutdown)
        signal.signal(signal.SIGINT, self._handle_shutdown)

    def _handle_shutdown(self, signum, frame) -> None:
        """Handle shutdown signals."""
        logger.info(f"Received signal {signum}, shutting down...")
        self._running = False

    def initialize_sensors(self) -> None:
        """Initialize the sensor fleet based on configuration."""
        logger.info(f"Initializing {self.config.num_sensors} sensors...")

        sensor_index = 0
        for zone_config in self.config.zones:
            zone_name = zone_config["name"]
            num_sensors = zone_config.get("num_sensors", 15)
            zone_obj = get_zone_config(zone_name)

            for i in range(num_sensors):
                if sensor_index >= self.config.num_sensors:
                    break

                # Get location for this sensor
                lat, lon, structure_id = get_sensor_location(zone_name, i)
                sensor_id = generate_sensor_id(zone_name, i)

                # Select firmware version
                firmware_versions = ["1.4.2", "1.4.1", "1.3.9"]
                firmware = random.choices(
                    firmware_versions,
                    weights=[0.6, 0.3, 0.1],
                    k=1
                )[0]

                # Create sensor config
                sensor_config = SensorConfig(
                    sensor_id=sensor_id,
                    zone=zone_name,
                    structure_id=structure_id,
                    lat=lat,
                    lon=lon,
                    firmware_version=firmware,
                )

                # Create sensor instance
                sensor = Sensor(sensor_config, zone_obj)
                self.sensors.append(sensor)
                sensor_index += 1

                logger.debug(f"Created sensor {sensor_id} at ({lat:.4f}, {lon:.4f})")

            if sensor_index >= self.config.num_sensors:
                break

        logger.info(f"Initialized {len(self.sensors)} sensors across {len(self.config.zones)} zones")

    def connect_mqtt(self) -> bool:
        """
        Connect to MQTT broker.

        Returns:
            True if connection successful
        """
        try:
            # Create MQTT client with protocol version 5
            self.mqtt_client = mqtt.Client(
                client_id=f"shm-simulator-{random.randint(1000, 9999)}",
                protocol=mqtt.MQTTv5,
            )

            # Set callbacks
            self.mqtt_client.on_connect = self._on_connect
            self.mqtt_client.on_disconnect = self._on_disconnect
            self.mqtt_client.on_publish = self._on_publish

            # Set authentication if provided
            if self.config.mqtt_username and self.config.mqtt_password:
                self.mqtt_client.username_pw_set(
                    self.config.mqtt_username,
                    self.config.mqtt_password
                )

            # Connect
            logger.info(f"Connecting to MQTT broker at {self.config.mqtt_host}:{self.config.mqtt_port}")
            self.mqtt_client.connect(
                self.config.mqtt_host,
                self.config.mqtt_port,
                keepalive=60
            )

            # Start network loop in background
            self.mqtt_client.loop_start()

            # Wait for connection
            time.sleep(2)

            return self.mqtt_client.is_connected()

        except Exception as e:
            logger.error(f"Failed to connect to MQTT broker: {e}")
            return False

    def _on_connect(self, client, userdata, flags, reason_code, properties=None) -> None:
        """MQTT connection callback."""
        if reason_code == 0:
            logger.info("Connected to MQTT broker successfully")
        else:
            logger.error(f"Failed to connect to MQTT broker: {reason_code}")

    def _on_disconnect(self, client, userdata, disconnect_flags, reason_code, properties=None) -> None:
        """MQTT disconnection callback."""
        logger.warning(f"Disconnected from MQTT broker: {reason_code}")

    def _on_publish(self, client, userdata, mid, reason_code=None, properties=None) -> None:
        """MQTT publish callback."""
        logger.debug(f"Message {mid} published")

    def publish_reading(self, sensor: Sensor, reading: Dict[str, Any]) -> bool:
        """
        Publish a sensor reading to MQTT.

        Args:
            sensor: The sensor that generated the reading
            reading: The reading data

        Returns:
            True if publish successful
        """
        if not self.mqtt_client or not self.mqtt_client.is_connected():
            logger.warning("MQTT client not connected, skipping publish")
            return False

        # Build topic: shm/{zone}/{sensor_id}/reading
        topic = f"shm/{sensor.zone}/{sensor.sensor_id}/reading"

        try:
            # Serialize and publish
            payload = json.dumps(reading)
            result = self.mqtt_client.publish(
                topic,
                payload,
                qos=1,  # At least once delivery
                retain=False
            )

            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                logger.debug(f"Published to {topic}: {len(payload)} bytes")
                return True
            else:
                logger.warning(f"Failed to publish to {topic}: {result.rc}")
                return False

        except Exception as e:
            logger.error(f"Error publishing reading: {e}")
            return False

    def run_single_cycle(self) -> Dict[str, int]:
        """
        Run a single publish cycle for all sensors.

        Returns:
            Statistics about the cycle
        """
        stats = {
            "published": 0,
            "offline": 0,
            "anomalies": 0,
            "errors": 0,
        }

        # Update weather
        self.weather.update()
        weather_factor = self.weather.get_degradation_factor()
        weather_desc = self.weather.get_weather_description()

        logger.info(f"Starting publish cycle - Weather: {weather_desc} (factor: {weather_factor:.2f})")

        # Stagger sensor readings over a portion of the interval
        stagger_range = min(30, self.config.publish_interval_sec * 0.5)

        for sensor in self.sensors:
            try:
                # Update sensor state
                sensor.update_state(weather_factor)

                if not sensor.is_online:
                    stats["offline"] += 1
                    continue

                # Force anomaly based on configured rate
                force_anomaly = random.random() < self.config.anomaly_rate

                # Generate reading
                reading = sensor.generate_reading(
                    weather_factor=weather_factor,
                    force_anomaly=force_anomaly,
                )

                if reading:
                    if reading["ml_inference"]["anomaly_detected"]:
                        stats["anomalies"] += 1

                    if self.publish_reading(sensor, reading):
                        stats["published"] += 1
                    else:
                        stats["errors"] += 1

                # Small stagger between sensors
                time.sleep(random.uniform(0, stagger_range / len(self.sensors)))

            except Exception as e:
                logger.error(f"Error processing sensor {sensor.sensor_id}: {e}")
                stats["errors"] += 1

        logger.info(
            f"Cycle complete - Published: {stats['published']}, "
            f"Offline: {stats['offline']}, "
            f"Anomalies: {stats['anomalies']}, "
            f"Errors: {stats['errors']}"
        )

        return stats

    def run(self) -> None:
        """Run the simulator continuously."""
        logger.info("Starting sensor fleet simulator...")

        # Initialize
        self.initialize_sensors()

        if not self.connect_mqtt():
            logger.error("Failed to connect to MQTT, exiting...")
            sys.exit(1)

        self._running = True

        try:
            cycle = 0
            while self._running:
                cycle += 1
                logger.info(f"=== Publish Cycle {cycle} ===")

                self.run_single_cycle()

                if self._running:
                    logger.info(f"Sleeping for {self.config.publish_interval_sec} seconds...")
                    # Sleep in small increments for responsive shutdown
                    for _ in range(self.config.publish_interval_sec):
                        if not self._running:
                            break
                        time.sleep(1)

        except KeyboardInterrupt:
            logger.info("Interrupted, shutting down...")
        finally:
            self.shutdown()

    def shutdown(self) -> None:
        """Clean shutdown of the simulator."""
        logger.info("Shutting down simulator...")
        self._running = False

        if self.mqtt_client:
            self.mqtt_client.loop_stop()
            self.mqtt_client.disconnect()
            logger.info("Disconnected from MQTT broker")


def main():
    """Main entry point."""
    # Load config
    config_path = os.getenv("CONFIG_PATH", "/app/config/simulation.yaml")

    # Try local path if running outside Docker
    if not Path(config_path).exists():
        local_path = Path(__file__).parent.parent / "config" / "simulation.yaml"
        if local_path.exists():
            config_path = str(local_path)

    config = SimulatorConfig(config_path)

    # Create and run simulator
    simulator = SensorFleetSimulator(config)
    simulator.run()


if __name__ == "__main__":
    main()
