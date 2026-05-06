"""
Tests for REST API

Comprehensive tests for FastAPI endpoints including:
- Sensor endpoints
- Zone endpoints
- Alert endpoints
- Dashboard endpoints
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch, MagicMock
from fastapi.testclient import TestClient

# Import after patching to avoid connection attempts
with patch('api.dependencies.init_db_pool', new_callable=AsyncMock):
    from api.main import app
    from api.dependencies import get_db


@pytest.fixture
def mock_db():
    """Mock database connection."""
    mock = AsyncMock()
    mock.fetch = AsyncMock(return_value=[])
    mock.fetchrow = AsyncMock(return_value=None)
    mock.fetchval = AsyncMock(return_value=0)
    return mock


@pytest.fixture
def client(mock_db):
    """Test client fixture with mocked database."""
    async def override_get_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


class TestHealthEndpoint:
    """Tests for health check endpoint."""

    def test_health_endpoint_exists(self, client):
        """Test health endpoint returns response."""
        with patch('api.main.check_database_health', new_callable=AsyncMock, return_value=True):
            response = client.get("/health")
            assert response.status_code == 200

    def test_health_returns_status(self, client):
        """Test health endpoint returns status field."""
        with patch('api.main.check_database_health', new_callable=AsyncMock, return_value=True):
            response = client.get("/health")
            data = response.json()
            assert "status" in data
            assert data["status"] in ["healthy", "degraded"]


class TestRootEndpoint:
    """Tests for root endpoint."""

    def test_root_returns_info(self, client):
        """Test root endpoint returns API info."""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "name" in data
        assert "version" in data


class TestSensorEndpoints:
    """Tests for sensor API endpoints."""

    @pytest.fixture
    def mock_sensor_rows(self):
        """Mock sensor data from database."""
        return [
            {
                "sensor_id": "SHM-RW-A001",
                "zone": "Zone-A",
                "lat": 14.5512,
                "lon": 121.0522,
                "status": "ACTIVE",
                "current_degradation": 15.5,
                "current_classification": "MINOR",
                "latest_reading_time": datetime.utcnow(),
            },
            {
                "sensor_id": "SHM-RW-A002",
                "zone": "Zone-A",
                "lat": 14.5520,
                "lon": 121.0530,
                "status": "ACTIVE",
                "current_degradation": 8.2,
                "current_classification": "HEALTHY",
                "latest_reading_time": datetime.utcnow(),
            },
        ]

    def test_list_sensors(self, client, mock_db, mock_sensor_rows):
        """Test listing sensors."""
        mock_db.fetch.return_value = mock_sensor_rows
        response = client.get("/api/v1/sensors")
        assert response.status_code == 200

    def test_list_sensors_filter_zone(self, client, mock_db, mock_sensor_rows):
        """Test filtering sensors by zone."""
        mock_db.fetch.return_value = [mock_sensor_rows[0]]
        response = client.get("/api/v1/sensors?zone=Zone-A")
        assert response.status_code == 200

    def test_get_sensor_not_found(self, client, mock_db):
        """Test getting non-existent sensor."""
        mock_db.fetchrow.return_value = None
        response = client.get("/api/v1/sensors/INVALID-001")
        assert response.status_code == 404


class TestZoneEndpoints:
    """Tests for zone API endpoints."""

    @pytest.fixture
    def mock_zone_stats(self):
        """Mock zone statistics."""
        return [
            {
                "zone": "Zone-A",
                "sensor_count": 20,
                "avg_degradation": 12.5,
                "max_degradation": 25.0,
            },
            {
                "zone": "Zone-B",
                "sensor_count": 15,
                "avg_degradation": 28.3,
                "max_degradation": 45.0,
            },
        ]

    def test_list_zones(self, client, mock_db, mock_zone_stats):
        """Test listing zones."""
        mock_db.fetch.return_value = mock_zone_stats
        response = client.get("/api/v1/zones")
        assert response.status_code == 200

    def test_zone_health_not_found(self, client, mock_db):
        """Test zone health for invalid zone."""
        mock_db.fetch.return_value = []
        response = client.get("/api/v1/zones/Zone-X/health")
        assert response.status_code == 404


class TestAlertEndpoints:
    """Tests for alert API endpoints."""

    @pytest.fixture
    def mock_alert_rows(self):
        """Mock alert data."""
        return [
            {
                "alert_id": 1,
                "time": datetime.utcnow(),
                "sensor_id": "SHM-RW-A001",
                "zone": "Zone-A",
                "alert_type": "DEGRADATION_SPIKE",
                "severity": "WARNING",
                "title": "Degradation Spike",
                "acknowledged": False,
            },
            {
                "alert_id": 2,
                "time": datetime.utcnow(),
                "sensor_id": "SHM-RW-B005",
                "zone": "Zone-B",
                "alert_type": "LOW_BATTERY",
                "severity": "INFO",
                "title": "Low Battery",
                "acknowledged": True,
            },
        ]

    def test_list_alerts(self, client, mock_db, mock_alert_rows):
        """Test listing alerts."""
        mock_db.fetch.return_value = mock_alert_rows
        response = client.get("/api/v1/alerts")
        assert response.status_code == 200

    def test_list_alerts_filter_severity(self, client, mock_db, mock_alert_rows):
        """Test filtering alerts by severity."""
        mock_db.fetch.return_value = [mock_alert_rows[0]]
        response = client.get("/api/v1/alerts?severity=WARNING")
        assert response.status_code == 200

    def test_list_alerts_filter_status(self, client, mock_db, mock_alert_rows):
        """Test filtering alerts by acknowledgement status."""
        mock_db.fetch.return_value = [mock_alert_rows[0]]
        response = client.get("/api/v1/alerts?status=unacknowledged")
        assert response.status_code == 200

    def test_get_alert_stats(self, client, mock_db):
        """Test getting alert statistics."""
        mock_db.fetchrow.return_value = {
            "total_count": 10,
            "unacknowledged_count": 3,
            "critical_count": 1,
            "warning_count": 5,
            "info_count": 4,
        }
        mock_db.fetch.return_value = [
            {"alert_type": "DEGRADATION_SPIKE", "count": 5},
            {"alert_type": "LOW_BATTERY", "count": 5},
        ]
        response = client.get("/api/v1/alerts/stats")
        assert response.status_code == 200
        data = response.json()
        assert data["total_count"] == 10

    def test_acknowledge_alert_not_found(self, client, mock_db):
        """Test acknowledging non-existent alert."""
        mock_db.fetchrow.return_value = None
        response = client.post(
            "/api/v1/alerts/999/acknowledge",
            json={"acknowledged_by": "test_user"}
        )
        assert response.status_code == 404


class TestDashboardEndpoints:
    """Tests for dashboard API endpoints."""

    @pytest.fixture
    def mock_dashboard_data(self):
        """Mock dashboard data."""
        return {
            "sensor_stats": {
                "total_sensors": 50,
                "active_sensors": 48,
                "offline_sensors": 2,
            },
            "structure_count": 17,
            "health_stats": {
                "avg_degradation": 22.5,
                "healthy": 30,
                "minor": 10,
                "moderate": 5,
                "severe": 3,
                "critical": 2,
            },
            "zone_stats": [
                {"zone": "Zone-A", "sensor_count": 20, "avg_degradation": 12.5},
                {"zone": "Zone-B", "sensor_count": 15, "avg_degradation": 25.3},
                {"zone": "Zone-C", "sensor_count": 15, "avg_degradation": 35.8},
            ],
            "alert_stats": {
                "alerts_24h": 15,
                "unacknowledged": 5,
                "critical": 2,
            },
            "anomaly_count": 8,
            "reading_count": 1200,
        }

    def test_dashboard_summary(self, client, mock_db, mock_dashboard_data):
        """Test dashboard summary endpoint."""
        d = mock_dashboard_data

        mock_db.fetchrow.side_effect = [
            d["sensor_stats"],
            d["health_stats"],
            d["alert_stats"],
        ]
        mock_db.fetchval.side_effect = [
            d["structure_count"],
            d["anomaly_count"],
            d["reading_count"],
        ]
        mock_db.fetch.return_value = d["zone_stats"]
        response = client.get("/api/v1/dashboard/summary")
        assert response.status_code == 200

    def test_get_structure_not_found(self, client, mock_db):
        """Test getting non-existent structure."""
        mock_db.fetchrow.return_value = None
        response = client.get("/api/v1/dashboard/structures/INVALID-001")
        assert response.status_code == 404


class TestAPIModels:
    """Tests for API Pydantic models."""

    def test_sensor_summary_model(self):
        """Test SensorSummary model."""
        from api.models.sensor import SensorSummary

        sensor = SensorSummary(
            sensor_id="TEST-001",
            zone="Zone-A",
            lat=14.55,
            lon=121.05,
            status="ACTIVE",
        )

        assert sensor.sensor_id == "TEST-001"
        assert sensor.current_degradation is None

    def test_alert_model(self):
        """Test Alert model."""
        from api.models.alert import Alert

        alert = Alert(
            alert_id=1,
            time=datetime.utcnow(),
            alert_type="TEST",
            severity="INFO",
            title="Test Alert",
        )

        assert alert.acknowledged is False

    def test_zone_health_model(self):
        """Test ZoneHealth schema."""
        from api.schemas.responses import ZoneHealth, ClassificationCounts

        health = ZoneHealth(
            zone="Zone-A",
            avg_degradation=15.5,
            max_degradation=30.0,
            min_degradation=5.0,
            sensor_count=20,
            active_sensors=18,
            classification_counts=ClassificationCounts(
                healthy=15,
                minor=3,
                moderate=2,
                severe=0,
                critical=0,
            ),
        )

        assert health.zone == "Zone-A"
        assert health.classification_counts.healthy == 15
