# API Documentation

## Overview

The Smart City SHM Platform REST API provides access to sensor data, health metrics, and alert management.

**Base URL**: `http://localhost:8000/api/v1`

**Interactive Docs**: `http://localhost:8000/docs` (Swagger UI)

## Authentication

Currently no authentication required (development mode).

For production, implement:
- API keys for service-to-service
- OAuth2/JWT for user access

## Endpoints

### Health Check

#### GET /health
Check API and database status.

**Response**
```json
{
  "status": "healthy",
  "version": "1.0.0",
  "database": "connected",
  "timestamp": "2025-01-15T14:32:17.123Z"
}
```

---

### Sensors

#### GET /api/v1/sensors
List all sensors with current health status.

**Query Parameters**
| Parameter | Type | Description |
|-----------|------|-------------|
| zone | string | Filter by zone (Zone-A, Zone-B, Zone-C) |
| status | string | Filter by status (ACTIVE, OFFLINE) |
| classification | string | Filter by health classification |

**Response**
```json
[
  {
    "sensor_id": "SHM-RW-A001",
    "zone": "Zone-A",
    "lat": 14.5512,
    "lon": 121.0522,
    "status": "ACTIVE",
    "current_degradation": 15.5,
    "current_classification": "MINOR",
    "latest_reading_time": "2025-01-15T14:30:00Z"
  }
]
```

#### GET /api/v1/sensors/{sensor_id}
Get detailed information for a specific sensor.

**Response**
```json
{
  "sensor_id": "SHM-RW-A001",
  "zone": "Zone-A",
  "structure_id": "PASIG-RW-A001",
  "structure_type": "river_wall",
  "lat": 14.5512,
  "lon": 121.0522,
  "install_date": "2024-01-15",
  "last_calibration": "2025-12-01",
  "firmware_version": "1.4.2",
  "status": "ACTIVE",
  "latest_reading_time": "2025-01-15T14:30:00Z",
  "current_degradation": 15.5,
  "current_classification": "MINOR",
  "battery_pct": 78,
  "anomaly_detected": false
}
```

#### GET /api/v1/sensors/{sensor_id}/readings
Get historical readings for a sensor.

**Query Parameters**
| Parameter | Type | Description |
|-----------|------|-------------|
| start | string | Start time (ISO format) |
| end | string | End time (ISO format) |
| limit | integer | Max readings (default 100, max 1000) |

**Response**
```json
[
  {
    "time": "2025-01-15T14:30:00Z",
    "sensor_id": "SHM-RW-A001",
    "zone": "Zone-A",
    "degradation_pct": 15.5,
    "classification": "MINOR",
    "anomaly_detected": false,
    "battery_pct": 78,
    "rolling_avg_1h": 15.2,
    "rolling_avg_24h": 14.8
  }
]
```

---

### Zones

#### GET /api/v1/zones
List all zones with health summary.

**Response**
```json
[
  {
    "zone": "Zone-A",
    "description": "BGC/Makati section - Newer infrastructure",
    "sensor_count": 20,
    "avg_degradation": 12.5,
    "health_status": "GOOD"
  }
]
```

#### GET /api/v1/zones/{zone}/health
Get detailed health metrics for a zone.

**Response**
```json
{
  "zone": "Zone-A",
  "avg_degradation": 12.5,
  "max_degradation": 25.0,
  "min_degradation": 5.2,
  "sensor_count": 20,
  "active_sensors": 18,
  "classification_counts": {
    "healthy": 15,
    "minor": 3,
    "moderate": 2,
    "severe": 0,
    "critical": 0
  },
  "anomaly_count_24h": 3,
  "alert_count_24h": 5,
  "worst_sensor": {
    "sensor_id": "SHM-RW-A015",
    "current_degradation": 25.0
  }
}
```

#### GET /api/v1/zones/{zone}/sensors
Get all sensors in a zone.

---

### Alerts

#### GET /api/v1/alerts
List alerts with optional filtering.

**Query Parameters**
| Parameter | Type | Description |
|-----------|------|-------------|
| status | string | "acknowledged", "unacknowledged", "all" |
| severity | string | INFO, WARNING, CRITICAL |
| zone | string | Filter by zone |
| alert_type | string | Filter by type |
| limit | integer | Max alerts (default 50, max 200) |

**Response**
```json
[
  {
    "alert_id": 123,
    "time": "2025-01-15T14:32:00Z",
    "sensor_id": "SHM-RW-A001",
    "zone": "Zone-A",
    "alert_type": "DEGRADATION_SPIKE",
    "severity": "WARNING",
    "title": "Degradation Spike Detected",
    "acknowledged": false
  }
]
```

#### GET /api/v1/alerts/stats
Get alert statistics.

**Query Parameters**
| Parameter | Type | Description |
|-----------|------|-------------|
| hours | integer | Hours to look back (default 24) |

**Response**
```json
{
  "total_count": 15,
  "unacknowledged_count": 5,
  "critical_count": 2,
  "warning_count": 8,
  "info_count": 5,
  "by_type": {
    "DEGRADATION_SPIKE": 5,
    "LOW_BATTERY": 3,
    "HIGH_ANOMALY_SCORE": 4,
    "CRITICAL_DEGRADATION": 3
  }
}
```

#### GET /api/v1/alerts/{alert_id}
Get detailed alert information.

#### POST /api/v1/alerts/{alert_id}/acknowledge
Acknowledge an alert.

**Request Body**
```json
{
  "acknowledged_by": "operator@example.com"
}
```

#### POST /api/v1/alerts/{alert_id}/resolve
Mark an alert as resolved.

---

### Dashboard

#### GET /api/v1/dashboard/summary
Get dashboard overview statistics.

**Response**
```json
{
  "total_sensors": 50,
  "active_sensors": 48,
  "offline_sensors": 2,
  "total_structures": 17,
  "fleet_avg_degradation": 22.5,
  "fleet_health_distribution": {
    "healthy": 30,
    "minor": 10,
    "moderate": 5,
    "severe": 3,
    "critical": 2
  },
  "zones": [
    {
      "zone": "Zone-A",
      "sensor_count": 20,
      "avg_degradation": 12.5,
      "health_status": "GOOD"
    }
  ],
  "alerts_24h": 15,
  "unacknowledged_alerts": 5,
  "critical_alerts": 2,
  "anomalies_24h": 8,
  "readings_24h": 1200,
  "last_updated": "2025-01-15T14:35:00Z"
}
```

#### GET /api/v1/dashboard/structures/{structure_id}
Get detailed structure information with sensors.

#### GET /api/v1/dashboard/structures
List all structures.

---

## Error Responses

### 404 Not Found
```json
{
  "detail": "Sensor SHM-RW-X999 not found"
}
```

### 400 Bad Request
```json
{
  "detail": "Alert already acknowledged"
}
```

### 500 Internal Server Error
```json
{
  "detail": "Internal server error"
}
```

---

## Rate Limiting

Not currently implemented. For production:
- 100 requests/minute per IP
- 1000 requests/minute per API key

## Pagination

For endpoints returning lists:
- Default page size: 50
- Maximum page size: 100
- Use `?page=2&page_size=25` for pagination
