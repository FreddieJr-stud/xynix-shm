"""
Stream Processor Main Application

Kafka consumer that processes sensor readings, computes statistics,
detects anomalies, and writes to TimescaleDB.
"""

import os
import sys
import json
import signal
import logging
import time
from datetime import datetime
from typing import Optional, List, Dict, Any

import psycopg2
from psycopg2.extras import execute_batch
from kafka import KafkaConsumer, KafkaProducer
from kafka.errors import KafkaError

from .models import SensorReading, ProcessedReading, Alert, ZoneHealth
from .processors import ReadingProcessor, ZoneAggregator, validate_reading_json
from .state_store import create_state_store

# Configure logging
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


class Config:
    """Configuration from environment variables."""

    KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
    KAFKA_TOPIC_RAW = os.getenv("KAFKA_TOPIC_RAW", "shm-readings-raw")
    KAFKA_TOPIC_PROCESSED = os.getenv("KAFKA_TOPIC_PROCESSED", "shm-readings-processed")
    KAFKA_TOPIC_ALERTS = os.getenv("KAFKA_TOPIC_ALERTS", "shm-alerts")
    KAFKA_TOPIC_ZONE_HEALTH = os.getenv("KAFKA_TOPIC_ZONE_HEALTH", "shm-zone-health")
    KAFKA_CONSUMER_GROUP = os.getenv("KAFKA_CONSUMER_GROUP", "shm-processor-group")

    DATABASE_URL = os.getenv(
        "DATABASE_URL",
        "postgresql://shm_admin:change-me-postgres-password@timescaledb:5432/shm_platform"
    )

    # Batch settings
    DB_BATCH_SIZE = int(os.getenv("DB_BATCH_SIZE", 50))
    DB_FLUSH_INTERVAL_SEC = int(os.getenv("DB_FLUSH_INTERVAL_SEC", 10))

    # Zone aggregation
    ZONE_AGGREGATION_INTERVAL_SEC = int(os.getenv("ZONE_AGGREGATION_INTERVAL_SEC", 300))


class DatabaseWriter:
    """Handles batch writes to TimescaleDB."""

    def __init__(self, connection_string: str, batch_size: int = 50):
        """
        Initialize database writer.

        Args:
            connection_string: PostgreSQL connection string
            batch_size: Number of records per batch insert
        """
        self.connection_string = connection_string
        self.batch_size = batch_size
        self.conn: Optional[psycopg2.extensions.connection] = None
        self.reading_buffer: List[ProcessedReading] = []
        self.alert_buffer: List[Alert] = []

    def connect(self) -> bool:
        """Connect to the database."""
        try:
            self.conn = psycopg2.connect(self.connection_string)
            self.conn.autocommit = False
            logger.info("Connected to TimescaleDB")
            return True
        except Exception as e:
            logger.error(f"Failed to connect to database: {e}")
            return False

    def close(self) -> None:
        """Close database connection."""
        if self.conn:
            self.flush_all()
            self.conn.close()
            logger.info("Disconnected from TimescaleDB")

    def add_reading(self, processed: ProcessedReading) -> None:
        """Add a reading to the buffer."""
        self.reading_buffer.append(processed)
        if len(self.reading_buffer) >= self.batch_size:
            self.flush_readings()

    def add_alert(self, alert: Alert) -> None:
        """Add an alert to the buffer."""
        self.alert_buffer.append(alert)
        if len(self.alert_buffer) >= 10:  # Smaller batch for alerts
            self.flush_alerts()

    def flush_readings(self) -> None:
        """Flush reading buffer to database."""
        if not self.reading_buffer or not self.conn:
            return

        try:
            cursor = self.conn.cursor()

            insert_sql = """
                INSERT INTO sensor_readings (
                    time, sensor_id, zone, structure_id,
                    lat, lon, reading_type,
                    sample_rate_hz, duration_ms, peak_amplitude, rms_amplitude,
                    dominant_freq_hz, spectral_centroid, spectral_rolloff, frequency_bins,
                    model_version, degradation_pct, confidence, classification,
                    anomaly_detected, anomaly_score,
                    battery_pct, solar_charging, internal_temp_c, firmware_version,
                    processed_at, rolling_avg_1h, rolling_avg_24h
                ) VALUES (
                    %s, %s, %s, %s,
                    %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s
                )
            """

            records = []
            for p in self.reading_buffer:
                r = p.reading
                records.append((
                    r.timestamp,
                    r.sensor_id,
                    r.location.zone,
                    r.location.structure_id,
                    r.location.lat,
                    r.location.lon,
                    r.reading_type,
                    r.raw_signal.sample_rate_hz,
                    r.raw_signal.duration_ms,
                    r.raw_signal.peak_amplitude,
                    r.raw_signal.rms_amplitude,
                    r.fft_analysis.dominant_freq_hz,
                    r.fft_analysis.spectral_centroid,
                    r.fft_analysis.spectral_rolloff,
                    json.dumps(r.fft_analysis.frequency_bins),
                    r.ml_inference.model_version,
                    r.ml_inference.degradation_pct,
                    r.ml_inference.confidence,
                    r.ml_inference.classification,
                    r.ml_inference.anomaly_detected,
                    r.ml_inference.anomaly_score,
                    r.device_status.battery_pct,
                    r.device_status.solar_charging,
                    r.device_status.internal_temp_c,
                    r.device_status.firmware_version,
                    datetime.utcnow(),
                    p.rolling_avg_1h,
                    p.rolling_avg_24h,
                ))

            execute_batch(cursor, insert_sql, records)
            self.conn.commit()

            logger.info(f"Flushed {len(records)} readings to database")
            self.reading_buffer = []

        except Exception as e:
            logger.error(f"Failed to flush readings: {e}")
            self.conn.rollback()

    def flush_alerts(self) -> None:
        """Flush alert buffer to database."""
        if not self.alert_buffer or not self.conn:
            return

        try:
            cursor = self.conn.cursor()

            insert_sql = """
                INSERT INTO alerts (
                    time, sensor_id, zone, structure_id,
                    alert_type, severity, title, message,
                    reading_id, threshold_value, actual_value
                ) VALUES (
                    %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s
                )
            """

            records = []
            for a in self.alert_buffer:
                records.append((
                    a.timestamp,
                    a.sensor_id,
                    a.zone,
                    a.structure_id,
                    a.alert_type,
                    a.severity,
                    a.title,
                    a.message,
                    a.reading_time,
                    a.threshold_value,
                    a.actual_value,
                ))

            execute_batch(cursor, insert_sql, records)
            self.conn.commit()

            logger.info(f"Flushed {len(records)} alerts to database")
            self.alert_buffer = []

        except Exception as e:
            logger.error(f"Failed to flush alerts: {e}")
            self.conn.rollback()

    def flush_all(self) -> None:
        """Flush all buffers."""
        self.flush_readings()
        self.flush_alerts()


class StreamProcessor:
    """
    Main stream processor application.

    Consumes from Kafka, processes readings, and produces to output topics.
    """

    def __init__(self):
        """Initialize the stream processor."""
        self.config = Config()
        self.consumer: Optional[KafkaConsumer] = None
        self.producer: Optional[KafkaProducer] = None
        self.db_writer: Optional[DatabaseWriter] = None
        self.state_store, self._using_redis = create_state_store()
        self.reading_processor = ReadingProcessor(state_store=self.state_store)
        self.zone_aggregator = ZoneAggregator(
            self.config.ZONE_AGGREGATION_INTERVAL_SEC
        )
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

    def connect_kafka(self) -> bool:
        """Connect to Kafka."""
        try:
            # Create consumer
            self.consumer = KafkaConsumer(
                self.config.KAFKA_TOPIC_RAW,
                bootstrap_servers=self.config.KAFKA_BOOTSTRAP_SERVERS.split(","),
                group_id=self.config.KAFKA_CONSUMER_GROUP,
                auto_offset_reset="latest",
                enable_auto_commit=True,
                value_deserializer=lambda m: json.loads(m.decode("utf-8")),
                consumer_timeout_ms=1000,  # 1 second timeout for polling
            )

            # Create producer
            self.producer = KafkaProducer(
                bootstrap_servers=self.config.KAFKA_BOOTSTRAP_SERVERS.split(","),
                value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            )

            logger.info("Connected to Kafka")
            return True

        except Exception as e:
            logger.error(f"Failed to connect to Kafka: {e}")
            return False

    def connect_database(self) -> bool:
        """Connect to TimescaleDB."""
        self.db_writer = DatabaseWriter(
            self.config.DATABASE_URL,
            self.config.DB_BATCH_SIZE
        )
        return self.db_writer.connect()

    def process_message(self, message) -> None:
        """Process a single Kafka message."""
        try:
            data = message.value

            # Handle Kafka Connect wrapper if present
            if isinstance(data, dict) and "payload" in data:
                data = data.get("payload", data)

            # If data is a string, try to parse it as JSON
            if isinstance(data, str):
                try:
                    data = json.loads(data)
                except json.JSONDecodeError:
                    logger.warning(f"Failed to parse message as JSON: {data[:100]}")
                    return

            # Validate
            is_valid, error = validate_reading_json(data)
            if not is_valid:
                logger.warning(f"Invalid reading: {error}")
                return

            # Parse reading
            reading = SensorReading.from_json(data)

            # Process
            processed, alerts = self.reading_processor.process(reading)

            # Add to zone aggregator
            self.zone_aggregator.add_reading(processed)

            # Write to database
            if self.db_writer:
                self.db_writer.add_reading(processed)
                for alert in alerts:
                    self.db_writer.add_alert(alert)

            # Publish processed reading
            if self.producer:
                self.producer.send(
                    self.config.KAFKA_TOPIC_PROCESSED,
                    value=data  # Forward enriched data
                )

            # Publish alerts
            for alert in alerts:
                if self.producer:
                    self.producer.send(
                        self.config.KAFKA_TOPIC_ALERTS,
                        value=alert.to_dict()
                    )
                logger.info(f"Alert: [{alert.severity}] {alert.title}")

        except Exception as e:
            logger.error(f"Error processing message: {e}", exc_info=True)

    def publish_zone_health(self) -> None:
        """Check and publish zone health aggregations."""
        health_updates = self.zone_aggregator.aggregate_all()

        for health in health_updates:
            if self.producer:
                self.producer.send(
                    self.config.KAFKA_TOPIC_ZONE_HEALTH,
                    value=health.to_dict()
                )
            logger.info(
                f"Zone {health.zone} health: avg={health.avg_degradation:.1f}%, "
                f"sensors={health.sensor_count}, anomalies={health.anomaly_count}"
            )

    def run(self) -> None:
        """Run the stream processor."""
        logger.info("Starting stream processor...")

        # Connect to services
        if not self.connect_kafka():
            logger.error("Failed to connect to Kafka, exiting...")
            sys.exit(1)

        # Retry database connection
        db_connected = False
        for attempt in range(10):
            if self.connect_database():
                db_connected = True
                break
            logger.warning(f"Database connection attempt {attempt + 1} failed, retrying...")
            time.sleep(5)

        if not db_connected:
            logger.error("Failed to connect to database, exiting...")
            sys.exit(1)

        self._running = True
        last_flush = datetime.utcnow()
        messages_processed = 0

        try:
            while self._running:
                # Poll for messages
                try:
                    for message in self.consumer:
                        if not self._running:
                            break

                        self.process_message(message)
                        messages_processed += 1

                        # Periodic flush
                        now = datetime.utcnow()
                        if (now - last_flush).total_seconds() > self.config.DB_FLUSH_INTERVAL_SEC:
                            if self.db_writer:
                                self.db_writer.flush_all()
                            self.publish_zone_health()
                            last_flush = now

                except StopIteration:
                    # No messages, do periodic tasks
                    now = datetime.utcnow()
                    if (now - last_flush).total_seconds() > self.config.DB_FLUSH_INTERVAL_SEC:
                        if self.db_writer:
                            self.db_writer.flush_all()
                        self.publish_zone_health()
                        last_flush = now

        except KeyboardInterrupt:
            logger.info("Interrupted, shutting down...")
        finally:
            self.shutdown()

        logger.info(f"Processed {messages_processed} messages total")

    def shutdown(self) -> None:
        """Clean shutdown."""
        logger.info("Shutting down stream processor...")
        self._running = False

        if self.db_writer:
            self.db_writer.close()

        if self.consumer:
            self.consumer.close()

        if self.producer:
            self.producer.flush()
            self.producer.close()

        logger.info("Stream processor shutdown complete")


def main():
    """Main entry point."""
    processor = StreamProcessor()
    processor.run()


if __name__ == "__main__":
    main()
