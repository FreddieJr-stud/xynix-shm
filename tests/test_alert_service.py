"""
Tests for Alert Service

Comprehensive tests for alert notification including:
- Console logging
- Webhook formatting
- Database writing
- Message processing
"""

import pytest
from datetime import datetime
from unittest.mock import MagicMock, patch, AsyncMock
import json

from alerts.alert_service import (
    ConsoleNotifier,
    WebhookNotifier,
    EmailNotifier,
    DatabaseWriter,
    AlertService,
    AlertConfig,
)


class TestConsoleNotifier:
    """Tests for console notification."""

    def test_send_returns_true(self, sample_alert_json):
        """Test console notifier always returns True."""
        notifier = ConsoleNotifier()
        result = notifier.send(sample_alert_json)
        assert result is True

    def test_send_handles_missing_fields(self):
        """Test console notifier handles incomplete alerts."""
        notifier = ConsoleNotifier()
        result = notifier.send({"title": "Test"})
        assert result is True


class TestWebhookNotifier:
    """Tests for webhook notification."""

    def test_init_with_url(self):
        """Test webhook notifier initialization."""
        notifier = WebhookNotifier("https://hooks.example.com/webhook")
        assert notifier.webhook_url == "https://hooks.example.com/webhook"

    def test_send_without_url_returns_false(self, sample_alert_json):
        """Test sending without URL returns False."""
        notifier = WebhookNotifier("")
        result = notifier.send(sample_alert_json)
        assert result is False

    def test_format_slack_message(self, sample_alert_json):
        """Test Slack message formatting."""
        notifier = WebhookNotifier("https://hooks.example.com")
        payload = notifier._format_slack_message(sample_alert_json)

        assert "attachments" in payload
        assert len(payload["attachments"]) == 1
        attachment = payload["attachments"][0]
        assert "color" in attachment
        assert "title" in attachment
        assert "fields" in attachment

    def test_format_slack_message_severity_colors(self):
        """Test Slack message has correct colors for severities."""
        notifier = WebhookNotifier("https://hooks.example.com")

        critical = notifier._format_slack_message({"severity": "CRITICAL", "title": "Test"})
        assert critical["attachments"][0]["color"] == "#ff0000"

        warning = notifier._format_slack_message({"severity": "WARNING", "title": "Test"})
        assert warning["attachments"][0]["color"] == "#ffcc00"

        info = notifier._format_slack_message({"severity": "INFO", "title": "Test"})
        assert info["attachments"][0]["color"] == "#0066ff"

    @patch('httpx.Client.post')
    def test_send_success(self, mock_post, sample_alert_json):
        """Test successful webhook send."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_post.return_value = mock_response

        notifier = WebhookNotifier("https://hooks.example.com")
        result = notifier.send(sample_alert_json)

        assert result is True
        mock_post.assert_called_once()

    @patch('httpx.Client.post')
    def test_send_failure(self, mock_post, sample_alert_json):
        """Test failed webhook send."""
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_post.return_value = mock_response

        notifier = WebhookNotifier("https://hooks.example.com")
        result = notifier.send(sample_alert_json)

        assert result is False

    @patch('httpx.Client.post')
    def test_send_exception(self, mock_post, sample_alert_json):
        """Test webhook send with exception."""
        mock_post.side_effect = Exception("Network error")

        notifier = WebhookNotifier("https://hooks.example.com")
        result = notifier.send(sample_alert_json)

        assert result is False


class TestEmailNotifier:
    """Tests for email notification stub."""

    def test_send_when_disabled(self, sample_alert_json):
        """Test email notifier returns False when disabled."""
        config = AlertConfig()
        config.email_enabled = False
        notifier = EmailNotifier(config)

        result = notifier.send(sample_alert_json)
        assert result is False

    def test_send_when_enabled(self, sample_alert_json):
        """Test email notifier returns True when enabled (stub)."""
        config = AlertConfig()
        config.email_enabled = True
        config.email_to = "test@example.com"
        config.email_from = "alerts@example.com"
        notifier = EmailNotifier(config)

        result = notifier.send(sample_alert_json)
        assert result is True


class TestDatabaseWriter:
    """Tests for database alert storage."""

    @patch('psycopg2.connect')
    def test_connect_success(self, mock_connect):
        """Test successful database connection."""
        mock_conn = MagicMock()
        mock_connect.return_value = mock_conn

        writer = DatabaseWriter("postgresql://test:test@localhost/test")
        result = writer.connect()

        assert result is True
        mock_connect.assert_called_once()

    @patch('psycopg2.connect')
    def test_connect_failure(self, mock_connect):
        """Test failed database connection."""
        mock_connect.side_effect = Exception("Connection failed")

        writer = DatabaseWriter("postgresql://test:test@localhost/test")
        result = writer.connect()

        assert result is False

    @patch('psycopg2.connect')
    def test_write_alert(self, mock_connect, sample_alert_json):
        """Test writing alert to database."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn

        writer = DatabaseWriter("postgresql://test:test@localhost/test")
        writer.connect()
        result = writer.write(sample_alert_json)

        assert result is True
        mock_cursor.execute.assert_called_once()

    def test_write_without_connection(self, sample_alert_json):
        """Test writing without connection returns False."""
        writer = DatabaseWriter("postgresql://test:test@localhost/test")
        result = writer.write(sample_alert_json)

        assert result is False


class TestAlertConfig:
    """Tests for alert configuration."""

    def test_default_values(self):
        """Test default configuration values."""
        config = AlertConfig()

        assert config.kafka_topic == "shm-alerts"
        assert config.webhook_enabled is False
        assert config.email_enabled is False

    @patch.dict('os.environ', {
        'KAFKA_BOOTSTRAP_SERVERS': 'kafka1:9092,kafka2:9092',
        'ALERT_WEBHOOK_ENABLED': 'true',
        'ALERT_WEBHOOK_URL': 'https://hooks.example.com',
    })
    def test_env_override(self):
        """Test environment variable override."""
        config = AlertConfig()

        assert config.kafka_servers == "kafka1:9092,kafka2:9092"
        assert config.webhook_enabled is True
        assert config.webhook_url == "https://hooks.example.com"


class TestAlertService:
    """Tests for alert service orchestration."""

    @patch('alerts.alert_service.KafkaConsumer')
    @patch('alerts.alert_service.DatabaseWriter')
    def test_initialization(self, mock_db, mock_kafka):
        """Test service initialization."""
        service = AlertService()

        assert service.console is not None
        assert service._running is False

    def test_process_alert_logs_to_console(self, sample_alert_json):
        """Test alert processing logs to console."""
        with patch('alerts.alert_service.KafkaConsumer'), \
             patch('alerts.alert_service.DatabaseWriter') as mock_db_class:

            mock_db = MagicMock()
            mock_db.connect.return_value = True
            mock_db.write.return_value = True
            mock_db_class.return_value = mock_db

            service = AlertService()
            service.db = mock_db

            # Should not raise
            service.process_alert(sample_alert_json)

            # Verify database write was called
            mock_db.write.assert_called_once_with(sample_alert_json)

    def test_process_alert_with_webhook(self, sample_alert_json):
        """Test alert processing with webhook enabled."""
        with patch('alerts.alert_service.KafkaConsumer'), \
             patch('alerts.alert_service.DatabaseWriter') as mock_db_class, \
             patch('alerts.alert_service.WebhookNotifier') as mock_webhook_class:

            mock_db = MagicMock()
            mock_db.connect.return_value = True
            mock_db.write.return_value = True
            mock_db_class.return_value = mock_db

            mock_webhook = MagicMock()
            mock_webhook.send.return_value = True
            mock_webhook_class.return_value = mock_webhook

            config = AlertConfig()
            config.webhook_enabled = True
            config.webhook_url = "https://hooks.example.com"

            service = AlertService(config)
            service.db = mock_db
            service.webhook = mock_webhook

            service.process_alert(sample_alert_json)

            mock_webhook.send.assert_called_once_with(sample_alert_json)


class TestAlertSeverityHandling:
    """Tests for handling different alert severities."""

    @pytest.mark.parametrize("severity,expected_color", [
        ("CRITICAL", "#ff0000"),
        ("WARNING", "#ffcc00"),
        ("INFO", "#0066ff"),
        ("UNKNOWN", "#808080"),
    ])
    def test_severity_colors(self, severity, expected_color):
        """Test correct color for each severity."""
        notifier = WebhookNotifier("https://hooks.example.com")
        payload = notifier._format_slack_message({
            "severity": severity,
            "title": "Test",
        })

        assert payload["attachments"][0]["color"] == expected_color


class TestAlertFieldValidation:
    """Tests for alert field handling."""

    def test_handles_missing_optional_fields(self):
        """Test processing alert with missing optional fields."""
        minimal_alert = {
            "alert_type": "TEST",
            "severity": "INFO",
            "title": "Test Alert",
            "timestamp": "2025-01-15T14:32:17.123Z",
            "reading_time": "2025-01-15T14:30:00.000Z",
        }

        notifier = ConsoleNotifier()
        result = notifier.send(minimal_alert)
        assert result is True

    def test_handles_all_fields(self, sample_alert_json):
        """Test processing alert with all fields."""
        notifier = ConsoleNotifier()
        result = notifier.send(sample_alert_json)
        assert result is True
