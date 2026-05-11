"""
Alert Service

Consumes alerts from Kafka and sends notifications via:
- Console logging (always)
- Webhook (configurable)
- Email stub (shows pattern, doesn't send)
"""

import os
import sys
import json
import signal
import logging
import time
from datetime import datetime
from typing import Optional, Dict, Any
from dataclasses import dataclass

import psycopg2
from kafka import KafkaConsumer
import httpx

# Configure logging
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@dataclass
class AlertConfig:
    """Alert service configuration."""
    kafka_servers: str = None
    kafka_topic: str = None
    kafka_group: str = None
    database_url: str = None
    webhook_enabled: bool = None
    webhook_url: str = None
    email_enabled: bool = None
    email_smtp_host: str = None
    email_from: str = None
    email_to: str = None

    def __post_init__(self):
        """Read environment variables at instantiation time."""
        if self.kafka_servers is None:
            self.kafka_servers = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
        if self.kafka_topic is None:
            self.kafka_topic = os.getenv("KAFKA_TOPIC_ALERTS", "shm-alerts")
        if self.kafka_group is None:
            self.kafka_group = os.getenv("KAFKA_CONSUMER_GROUP", "shm-alert-service")
        if self.database_url is None:
            self.database_url = os.getenv(
                "DATABASE_URL",
                "postgresql://shm_admin:change-me-postgres-password@timescaledb:5432/shm_platform"
            )
        if self.webhook_enabled is None:
            self.webhook_enabled = os.getenv("ALERT_WEBHOOK_ENABLED", "false").lower() == "true"
        if self.webhook_url is None:
            self.webhook_url = os.getenv("ALERT_WEBHOOK_URL", "")
        if self.email_enabled is None:
            self.email_enabled = os.getenv("ALERT_EMAIL_ENABLED", "false").lower() == "true"
        if self.email_smtp_host is None:
            self.email_smtp_host = os.getenv("ALERT_EMAIL_SMTP_HOST", "")
        if self.email_from is None:
            self.email_from = os.getenv("ALERT_EMAIL_FROM", "")
        if self.email_to is None:
            self.email_to = os.getenv("ALERT_EMAIL_TO", "")


class ConsoleNotifier:
    """Sends alerts to console log."""

    SEVERITY_COLORS = {
        "CRITICAL": "\033[91m",  # Red
        "WARNING": "\033[93m",   # Yellow
        "INFO": "\033[94m",      # Blue
    }
    RESET = "\033[0m"

    def send(self, alert: Dict[str, Any]) -> bool:
        """Log alert to console with color coding."""
        severity = alert.get("severity", "INFO")
        color = self.SEVERITY_COLORS.get(severity, "")

        logger.info(
            f"{color}[{severity}]{self.RESET} "
            f"{alert.get('title', 'Alert')} - "
            f"Sensor: {alert.get('sensor_id', 'N/A')} | "
            f"Zone: {alert.get('zone', 'N/A')} | "
            f"{alert.get('message', '')}"
        )
        return True


class WebhookNotifier:
    """Sends alerts to a webhook URL (Slack/Discord compatible)."""

    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url
        self.client = httpx.Client(timeout=10.0)

    def send(self, alert: Dict[str, Any]) -> bool:
        """Send alert to webhook."""
        if not self.webhook_url:
            logger.debug("Webhook URL not configured, skipping")
            return False

        try:
            # Format for Slack/Discord
            payload = self._format_slack_message(alert)

            response = self.client.post(
                self.webhook_url,
                json=payload,
                headers={"Content-Type": "application/json"},
            )

            if response.status_code == 200:
                logger.debug(f"Webhook sent successfully: {alert.get('title')}")
                return True
            else:
                logger.warning(f"Webhook failed: {response.status_code}")
                return False

        except Exception as e:
            logger.error(f"Webhook error: {e}")
            return False

    def _format_slack_message(self, alert: Dict[str, Any]) -> Dict:
        """Format alert as Slack message."""
        severity = alert.get("severity", "INFO")
        color = {
            "CRITICAL": "#ff0000",
            "WARNING": "#ffcc00",
            "INFO": "#0066ff",
        }.get(severity, "#808080")

        return {
            "attachments": [
                {
                    "color": color,
                    "title": f"[{severity}] {alert.get('title', 'Alert')}",
                    "text": alert.get("message", ""),
                    "fields": [
                        {"title": "Sensor", "value": alert.get("sensor_id", "N/A"), "short": True},
                        {"title": "Zone", "value": alert.get("zone", "N/A"), "short": True},
                        {"title": "Type", "value": alert.get("alert_type", "N/A"), "short": True},
                        {"title": "Time", "value": alert.get("timestamp", "N/A"), "short": True},
                    ],
                    "footer": "SHM Platform Alert Service",
                    "ts": int(datetime.utcnow().timestamp()),
                }
            ]
        }

    def close(self):
        """Close HTTP client."""
        self.client.close()


class EmailNotifier:
    """
    Email notification stub.

    This demonstrates the pattern for email notifications.
    In production, integrate with SendGrid, Mailgun, or SMTP.
    """

    def __init__(self, config: AlertConfig):
        self.config = config

    def send(self, alert: Dict[str, Any]) -> bool:
        """Send email notification (stub)."""
        if not self.config.email_enabled:
            return False

        # Demonstrate what would be sent
        logger.info(
            f"[EMAIL STUB] Would send email:\n"
            f"  To: {self.config.email_to}\n"
            f"  From: {self.config.email_from}\n"
            f"  Subject: [SHM Alert] {alert.get('severity')}: {alert.get('title')}\n"
            f"  Body: {alert.get('message')}"
        )

        # In production, use smtplib or a service like:
        # - SendGrid: sendgrid.SendGridAPIClient()
        # - Mailgun: requests.post('https://api.mailgun.net/v3/...')
        # - AWS SES: boto3.client('ses').send_email()

        return True


class DatabaseWriter:
    """Writes alerts to TimescaleDB."""

    def __init__(self, connection_string: str):
        self.connection_string = connection_string
        self.conn: Optional[psycopg2.extensions.connection] = None

    def connect(self) -> bool:
        """Connect to database."""
        try:
            self.conn = psycopg2.connect(self.connection_string)
            self.conn.autocommit = True
            logger.info("Connected to database for alert storage")
            return True
        except Exception as e:
            logger.error(f"Database connection failed: {e}")
            return False

    def write(self, alert: Dict[str, Any]) -> bool:
        """Write alert to database."""
        if not self.conn:
            return False

        try:
            cursor = self.conn.cursor()
            cursor.execute(
                """
                INSERT INTO alerts (
                    time, sensor_id, zone, structure_id,
                    alert_type, severity, title, message,
                    reading_id, threshold_value, actual_value
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                )
                """,
                (
                    datetime.fromisoformat(alert.get("timestamp", "").replace("Z", "+00:00")),
                    alert.get("sensor_id"),
                    alert.get("zone"),
                    alert.get("structure_id"),
                    alert.get("alert_type"),
                    alert.get("severity"),
                    alert.get("title"),
                    alert.get("message"),
                    datetime.fromisoformat(alert.get("reading_time", "").replace("Z", "+00:00"))
                        if alert.get("reading_time") else None,
                    alert.get("threshold_value"),
                    alert.get("actual_value"),
                ),
            )
            return True
        except Exception as e:
            logger.error(f"Failed to write alert to database: {e}")
            return False

    def close(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()


class AlertService:
    """
    Main alert service.

    Consumes alerts from Kafka and dispatches to notifiers.
    """

    def __init__(self, config: Optional[AlertConfig] = None):
        self.config = config or AlertConfig()
        self.consumer: Optional[KafkaConsumer] = None
        self._running = False

        # Initialize notifiers
        self.console = ConsoleNotifier()
        self.webhook = WebhookNotifier(self.config.webhook_url) if self.config.webhook_enabled else None
        self.email = EmailNotifier(self.config) if self.config.email_enabled else None
        self.db = DatabaseWriter(self.config.database_url)

        self._setup_signal_handlers()

    def _setup_signal_handlers(self):
        """Setup graceful shutdown."""
        signal.signal(signal.SIGTERM, self._handle_shutdown)
        signal.signal(signal.SIGINT, self._handle_shutdown)

    def _handle_shutdown(self, signum, frame):
        """Handle shutdown signal."""
        logger.info(f"Received signal {signum}, shutting down...")
        self._running = False

    def connect(self) -> bool:
        """Connect to Kafka and database."""
        try:
            self.consumer = KafkaConsumer(
                self.config.kafka_topic,
                bootstrap_servers=self.config.kafka_servers.split(","),
                group_id=self.config.kafka_group,
                auto_offset_reset="latest",
                enable_auto_commit=True,
                value_deserializer=lambda m: json.loads(m.decode("utf-8")),
                consumer_timeout_ms=1000,
            )
            logger.info(f"Connected to Kafka topic: {self.config.kafka_topic}")

            # Connect to database (retry a few times)
            for attempt in range(5):
                if self.db.connect():
                    break
                logger.warning(f"Database connection attempt {attempt + 1} failed, retrying...")
                time.sleep(3)

            return True

        except Exception as e:
            logger.error(f"Failed to connect: {e}")
            return False

    def process_alert(self, alert: Dict[str, Any]) -> None:
        """Process a single alert through all notifiers."""
        # Always log to console
        self.console.send(alert)

        # Write to database
        self.db.write(alert)

        # Send to webhook if enabled
        if self.webhook:
            self.webhook.send(alert)

        # Send email if enabled
        if self.email:
            self.email.send(alert)

    def run(self) -> None:
        """Run the alert service."""
        logger.info("Starting Alert Service...")

        if not self.connect():
            logger.error("Failed to initialize, exiting...")
            sys.exit(1)

        self._running = True
        alerts_processed = 0

        try:
            while self._running:
                try:
                    for message in self.consumer:
                        if not self._running:
                            break

                        alert = message.value
                        self.process_alert(alert)
                        alerts_processed += 1

                except StopIteration:
                    # No messages, continue
                    pass

        except KeyboardInterrupt:
            logger.info("Interrupted, shutting down...")
        finally:
            self.shutdown()

        logger.info(f"Processed {alerts_processed} alerts total")

    def shutdown(self) -> None:
        """Clean shutdown."""
        logger.info("Shutting down Alert Service...")
        self._running = False

        if self.consumer:
            self.consumer.close()

        if self.webhook:
            self.webhook.close()

        self.db.close()

        logger.info("Alert Service shutdown complete")


def main():
    """Main entry point."""
    service = AlertService()
    service.run()


if __name__ == "__main__":
    main()
