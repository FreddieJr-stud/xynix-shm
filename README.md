# Smart City Structural Health Monitoring Platform

Cloud platform for an ESP32 structural-health monitor built for the **Xynix Innovation Competition** (representing UP Diliman, Top 10 of 92 national teams). A complete streaming data pipeline — MQTT → Kafka → TimescaleDB → FastAPI + Grafana — designed to scale from a single prototype sensor to a city-wide deployment of 50+ sensors along the Pasig River.

> **Screenshot placeholder:** After running `docker-compose up -d`, capture the Grafana geomap dashboard showing sensors along the Pasig River and place at `docs/screenshots/grafana-geomap.png`. Then embed here with:
> `![Grafana Dashboard](docs/screenshots/grafana-geomap.png)`

## Background

This project was developed as the **data engineering layer** for an embedded system I built for the **Xynix Innovation Competition** (representing UP Diliman). The original ESP32-based device:

- Records raw acoustic signals from "knock tests" on concrete walls
- Performs FFT analysis to extract frequency characteristics
- Runs an edge ML model for structural health classification
- Outputs degradation percentage and pass/fail status
- Detects anomalies based on amplitude thresholds and pattern signatures

This platform demonstrates how to scale that prototype to a **smart city deployment** with real-time streaming, storage, visualization, and alerting.

## Architecture

```mermaid
flowchart LR
    subgraph Sensors["Sensor Fleet (Simulated)"]
        S1[Sensor 1]
        S2[Sensor 2]
        SN[Sensor N]
    end

    subgraph Ingestion["Message Ingestion"]
        MQTT[Mosquitto<br/>MQTT Broker]
        KC[Kafka Connect<br/>MQTT Source]
        K[Apache Kafka]
    end

    subgraph Processing["Stream Processing"]
        SP[Stream Processor<br/>kafka-python]
        AS[Alert Service]
    end

    subgraph Storage["Time-Series Storage"]
        TS[(TimescaleDB)]
    end

    subgraph Presentation["Presentation Layer"]
        API[FastAPI<br/>REST API]
        G[Grafana<br/>Dashboard]
    end

    S1 & S2 & SN --> MQTT
    MQTT --> KC --> K
    K --> SP --> TS
    K --> AS --> TS
    TS --> API
    TS --> G
```

## Tech Stack

| Component | Technology | Why |
|-----------|------------|-----|
| Message Broker | **Eclipse Mosquitto** | Industry-standard MQTT broker, lightweight, perfect for IoT |
| Stream Platform | **Apache Kafka** | Durable, replayable event streaming with at-least-once semantics |
| MQTT-Kafka Bridge | **Kafka Connect + Lenses Stream Reactor** | Declarative connector config, no custom code needed |
| Stream Processing | **kafka-python** | Full control over processing logic, Python ecosystem |
| Time-Series DB | **TimescaleDB** | PostgreSQL extension with hypertables, continuous aggregates, retention policies |
| REST API | **FastAPI** | Modern async Python, automatic OpenAPI docs, Pydantic validation |
| Visualization | **Grafana** | Rich dashboards, native PostgreSQL/TimescaleDB support, geomap plugin |
| Containerization | **Docker Compose** | Single-command deployment, reproducible environments |

## Features

### Sensor Simulation
- Simulates 50 sensors across 3 zones along the Pasig River
- Realistic degradation patterns based on infrastructure age
- Weather effects on readings (rain correlation)
- Battery simulation with solar charging
- Anomaly injection (~2% of readings)
- Sensor failure simulation

### Stream Processing
- Rolling statistics (1h, 24h averages) per sensor
- Multi-rule anomaly detection:
  - Degradation spike > 10 points above 24h average
  - Anomaly score > 0.7
  - Battery < 10%
  - Critical degradation > 75%
- Zone-level health aggregation (every 5 minutes)
- Batch database writes for efficiency

### API Endpoints
```
GET  /api/v1/sensors                     # List all sensors
GET  /api/v1/sensors/{sensor_id}         # Sensor details
GET  /api/v1/sensors/{sensor_id}/readings # Historical readings
GET  /api/v1/zones                       # Zone summaries
GET  /api/v1/zones/{zone}/health         # Zone health metrics
GET  /api/v1/alerts                      # List alerts (filterable)
POST /api/v1/alerts/{id}/acknowledge     # Acknowledge alert
GET  /api/v1/dashboard/summary           # Dashboard stats
GET  /api/v1/dashboard/structures/{id}   # Structure details
```

### Grafana Dashboard
- **City Map**: Sensor locations along Pasig River with color-coded health
- **Fleet Health Distribution**: Pie chart of classifications
- **Zone Health Gauges**: Per-zone average degradation
- **Degradation Trends**: Time-series by zone
- **Alert Feed**: Recent alerts with severity coloring
- **Battery Status**: Low battery sensors table

## Quick Start

### Prerequisites
- Docker and Docker Compose
- 8GB+ RAM recommended

### Run the Platform

```bash
# Clone the repository
git clone <repo-url>
cd xynix-shm-platform

# Start all services
docker-compose up -d

# Wait for services to initialize (~2 minutes)
docker-compose logs -f
```

### Access Points

| Service | URL | Credentials |
|---------|-----|-------------|
| **Grafana Dashboard** | http://localhost:3000 | admin / shm_grafana_2024 |
| **REST API Docs** | http://localhost:8000/docs | - |
| **API Health** | http://localhost:8000/health | - |
| **Kafka Connect** | http://localhost:8083/connectors | - |

### Demo Walkthrough

1. **View Dashboard**: Open Grafana at http://localhost:3000
2. **Check Sensors**: Watch the map populate with sensor markers
3. **Monitor Alerts**: See alerts appear in the alert feed
4. **Query API**: Explore the API at http://localhost:8000/docs
5. **Check Kafka**: `docker exec shm-kafka kafka-topics --list --bootstrap-server localhost:9092`

### Accelerated Demo Mode

For faster demonstration (readings every 5 seconds instead of 15 minutes):

```bash
SIMULATION_ACCELERATED=true docker-compose up -d
```

## Project Structure

```
xynix-shm-platform/
├── config/
│   ├── simulation.yaml          # Sensor simulation config
│   ├── mosquitto/               # MQTT broker config
│   └── grafana/                 # Grafana provisioning
├── sensor_simulator/            # Python sensor fleet simulator
├── ingestion/                   # Kafka Connect configuration
├── stream_processor/            # kafka-python stream processing
├── database/                    # TimescaleDB schema & migrations
├── api/                         # FastAPI REST application
├── alerts/                      # Alert notification service
├── tests/                       # Comprehensive test suite
├── docs/                        # Additional documentation
├── docker-compose.yml           # Full platform orchestration
└── README.md
```

## Data Schema

### Sensor Reading (MQTT/Kafka Message)
```json
{
  "sensor_id": "SHM-RW-A001",
  "location": {
    "lat": 14.5512,
    "lon": 121.0522,
    "zone": "Zone-A",
    "structure_id": "PASIG-RW-A001"
  },
  "timestamp": "2025-01-15T14:32:17.123Z",
  "raw_signal": {
    "peak_amplitude": 0.73,
    "rms_amplitude": 0.42
  },
  "fft_analysis": {
    "dominant_freq_hz": 847.3,
    "spectral_centroid": 1250.5
  },
  "ml_inference": {
    "degradation_pct": 23.5,
    "classification": "MINOR",
    "anomaly_detected": false
  },
  "device_status": {
    "battery_pct": 78,
    "solar_charging": true
  }
}
```

### Classification Levels
| Level | Degradation % | Action |
|-------|---------------|--------|
| HEALTHY | 0-15% | Normal operation |
| MINOR | 15-30% | Schedule inspection |
| MODERATE | 30-50% | Priority inspection |
| SEVERE | 50-75% | Urgent inspection |
| CRITICAL | 75-100% | Immediate action required |

## Running Tests

```bash
# Install dev dependencies
pip install -r requirements.txt

# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=. --cov-report=html

# Run specific test file
pytest tests/test_simulator.py -v
```

## Configuration

Key environment variables (see `.env.example`):

```bash
# Simulation
SIMULATION_NUM_SENSORS=50
SIMULATION_ACCELERATED=false

# Kafka
KAFKA_BOOTSTRAP_SERVERS=kafka:9092

# Database
DATABASE_URL=postgresql://shm_admin:password@timescaledb:5432/shm_platform

# Alerts
ALERT_WEBHOOK_ENABLED=false
ALERT_WEBHOOK_URL=https://hooks.slack.com/...
```

## Skills Demonstrated

- **Stream Processing**: Kafka consumers, rolling windows, stateful processing, at-least-once delivery with deduplication
- **Time-Series Data**: TimescaleDB hypertables, continuous aggregates, retention policies
- **API Design**: RESTful endpoints, async Python, OpenAPI documentation
- **Data Modeling**: Sensor telemetry schema, dimensional modeling
- **Infrastructure as Code**: Docker Compose orchestration
- **Testing**: pytest fixtures, mocking, parameterized tests
- **IoT Patterns**: MQTT pub/sub, sensor simulation, edge-to-cloud architecture

## Limitations

This is a portfolio/demo platform. Known limitations that would need attention for production:

- **In-memory rolling window state**: The stream processor (`processors.py`) keeps per-sensor rolling statistics (1h/24h averages) in a Python `defaultdict`. If the processor container restarts, all window state is lost and must rebuild from incoming messages. For production, this state should be persisted to Redis (a stub integration is included — see `config/redis.conf`) or backed by Kafka Streams' state stores.
- **At-least-once processing**: The current `kafka-python` consumer uses auto-commit (`enable_auto_commit=True`). This guarantees at-least-once delivery, meaning duplicate messages can occur after consumer restarts. The database schema uses `ON CONFLICT DO NOTHING` on the primary key to safely handle duplicates, but exactly-once would require transactional producers or a framework like Apache Flink.
- **CORS**: The FastAPI server allows all origins (`allow_origins=["*"]`) for development convenience. A production deployment should restrict this to specific dashboard domains.
- **No authentication on API/Grafana**: Default credentials are documented; production would require OAuth2/SSO integration.

## Security Considerations

- **MQTT password**: The Mosquitto password file (`config/mosquitto/password.txt`) is excluded via `.gitignore`. Generate fresh credentials at runtime using `scripts/generate-mosquitto-password.sh`.
- **Database credentials**: Use environment variables (`.env`, excluded from git). Example values in `.env.example` are for local development only.
- **CORS**: The API allows all origins in development mode. Restrict before deploying to a public endpoint.
- **Grafana**: Default admin password is for local development; change for any shared deployment.

## Future Improvements

For a production deployment, consider:

1. **Kubernetes**: Replace Docker Compose with K8s for horizontal scaling
2. **Schema Registry**: Add Confluent Schema Registry for Avro schemas
3. **Apache Flink**: Replace kafka-python with Flink for exactly-once semantics
4. **Redis**: Add Redis for caching API responses
5. **ML Pipeline**: Integrate MLflow for model versioning and retraining
6. **Monitoring**: Add Prometheus/Grafana for infrastructure observability
7. **Security**: Implement OAuth2, TLS everywhere, secrets management
8. **Multi-tenancy**: Support multiple cities/organizations

## License

MIT License - see LICENSE file for details.

---

Built as a portfolio project demonstrating data engineering skills for real-time IoT analytics.
