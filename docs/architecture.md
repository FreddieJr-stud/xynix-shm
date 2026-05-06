# Architecture Documentation

## System Overview

The Smart City Structural Health Monitoring Platform is a streaming data pipeline that ingests sensor telemetry, processes it in real-time, stores time-series data, and exposes it via REST API and dashboards.

## Component Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              SENSOR LAYER                                    │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐           ┌──────────┐            │
│  │ Sensor 1 │  │ Sensor 2 │  │ Sensor 3 │    ...    │ Sensor N │            │
│  │ (Zone-A) │  │ (Zone-A) │  │ (Zone-B) │           │ (Zone-C) │            │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘           └────┬─────┘            │
│       │             │             │                      │                   │
│       └─────────────┴─────────────┴──────────────────────┘                   │
│                                   │ MQTT                                     │
│                                   ▼                                          │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                           INGESTION LAYER                                    │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                     Eclipse Mosquitto (MQTT Broker)                  │    │
│  │                   Topic: shm/{zone}/{sensor_id}/reading              │    │
│  └──────────────────────────────┬──────────────────────────────────────┘    │
│                                 │                                            │
│  ┌──────────────────────────────▼──────────────────────────────────────┐    │
│  │                    Kafka Connect (MQTT Source)                       │    │
│  │              Lenses Stream Reactor MQTT Connector                    │    │
│  └──────────────────────────────┬──────────────────────────────────────┘    │
│                                 │                                            │
│  ┌──────────────────────────────▼──────────────────────────────────────┐    │
│  │                        Apache Kafka                                  │    │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐               │    │
│  │  │shm-readings- │  │shm-readings- │  │ shm-alerts   │               │    │
│  │  │    raw       │  │  processed   │  │              │               │    │
│  │  │ (6 partitions)│  │ (6 partitions)│  │(3 partitions)│               │    │
│  │  └──────────────┘  └──────────────┘  └──────────────┘               │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                          PROCESSING LAYER                                    │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                     Stream Processor (kafka-python)                  │    │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌────────────┐ │    │
│  │  │  Validate   │─▶│   Enrich    │─▶│  Rolling    │─▶│  Anomaly   │ │    │
│  │  │   JSON      │  │   Data      │  │   Stats     │  │ Detection  │ │    │
│  │  └─────────────┘  └─────────────┘  └─────────────┘  └────────────┘ │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                        Alert Service                                 │    │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                  │    │
│  │  │   Console   │  │   Webhook   │  │   Email     │                  │    │
│  │  │   Logger    │  │   (Slack)   │  │   (Stub)    │                  │    │
│  │  └─────────────┘  └─────────────┘  └─────────────┘                  │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                           STORAGE LAYER                                      │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                      TimescaleDB (PostgreSQL)                        │    │
│  │                                                                      │    │
│  │  ┌──────────────────────────────────────────────────────────────┐   │    │
│  │  │ HYPERTABLES                                                   │   │    │
│  │  │  • sensor_readings (time-partitioned, 1-day chunks)          │   │    │
│  │  │  • alerts                                                     │   │    │
│  │  └──────────────────────────────────────────────────────────────┘   │    │
│  │                                                                      │    │
│  │  ┌──────────────────────────────────────────────────────────────┐   │    │
│  │  │ CONTINUOUS AGGREGATES                                         │   │    │
│  │  │  • sensor_hourly (1-hour buckets)                            │   │    │
│  │  │  • sensor_daily (1-day buckets)                              │   │    │
│  │  │  • zone_hourly (zone-level aggregations)                     │   │    │
│  │  └──────────────────────────────────────────────────────────────┘   │    │
│  │                                                                      │    │
│  │  ┌──────────────────────────────────────────────────────────────┐   │    │
│  │  │ DIMENSION TABLES                                              │   │    │
│  │  │  • sensors (device metadata)                                  │   │    │
│  │  │  • structures (infrastructure metadata)                       │   │    │
│  │  └──────────────────────────────────────────────────────────────┘   │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                        PRESENTATION LAYER                                    │
│  ┌──────────────────────────────┐  ┌──────────────────────────────────┐    │
│  │      FastAPI REST API        │  │         Grafana Dashboard         │    │
│  │                              │  │                                   │    │
│  │  • /api/v1/sensors           │  │  • Geomap with sensor markers    │    │
│  │  • /api/v1/zones             │  │  • Zone health gauges            │    │
│  │  • /api/v1/alerts            │  │  • Degradation trends            │    │
│  │  • /api/v1/dashboard         │  │  • Alert feed                    │    │
│  │                              │  │  • Battery status table          │    │
│  │  OpenAPI docs at /docs       │  │                                   │    │
│  └──────────────────────────────┘  └──────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Data Flow

### 1. Sensor Reading Generation
```
Sensor → MQTT Message → Mosquitto Broker
```

Each simulated sensor:
1. Generates readings every 15 minutes (configurable)
2. Publishes to topic `shm/{zone}/{sensor_id}/reading`
3. Uses QoS 1 (at-least-once delivery)

### 2. Message Ingestion
```
Mosquitto → Kafka Connect → Kafka Topic
```

Kafka Connect:
1. Subscribes to `shm/#` (all SHM topics)
2. Converts MQTT messages to Kafka records
3. Produces to `shm-readings-raw` topic
4. Partitions by zone for parallel processing

### 3. Stream Processing
```
Kafka (raw) → Processor → Kafka (processed) + TimescaleDB
```

The stream processor:
1. Consumes from `shm-readings-raw`
2. Validates JSON structure
3. Maintains per-sensor state (rolling windows)
4. Computes 1h and 24h averages
5. Detects anomalies based on thresholds
6. Produces alerts to `shm-alerts`
7. Batch inserts to TimescaleDB

### 4. Alert Processing
```
Kafka (alerts) → Alert Service → Notifications + Database
```

The alert service:
1. Consumes from `shm-alerts`
2. Logs to console (always)
3. Sends to webhook (if configured)
4. Writes to alerts table

## Key Design Decisions

### Why MQTT + Kafka (not just Kafka)?

- **MQTT** is the IoT standard - real ESP32 devices speak MQTT natively
- **Kafka** provides durability, replayability, and exactly-once semantics
- The combination allows seamless transition from simulation to real hardware

### Why TimescaleDB (not InfluxDB)?

- SQL familiarity - easier to query with standard tools
- PostgreSQL ecosystem - foreign data wrappers, extensions
- Continuous aggregates - automatic rollups without external scheduling
- Better JOIN support for dimensional data

### Why kafka-python (not Flink/Spark)?

- Simpler setup for portfolio demonstration
- Full control over processing logic
- Sufficient for moderate message volumes
- Easy transition to Flink if scaling needed

### Why Separate Alert Service?

- Single responsibility - one service per concern
- Independent scaling - alerts can be processed separately
- Pluggable notifications - easy to add new channels

## Scaling Considerations

### Current Design (Single Node)
- ~50 sensors, 4 readings/hour each = 200 messages/hour
- Single Kafka broker, single processor
- Suitable for demonstration and small pilots

### Production Scaling
```
                    ┌─────────────────┐
                    │   Load Balancer │
                    └────────┬────────┘
                             │
         ┌───────────────────┼───────────────────┐
         │                   │                   │
    ┌────▼────┐        ┌────▼────┐        ┌────▼────┐
    │  API-1  │        │  API-2  │        │  API-3  │
    └─────────┘        └─────────┘        └─────────┘
                             │
                    ┌────────▼────────┐
                    │ TimescaleDB     │
                    │ (Primary)       │
                    └────────┬────────┘
                             │
                    ┌────────▼────────┐
                    │ TimescaleDB     │
                    │ (Replicas)      │
                    └─────────────────┘
```

For 1000+ sensors:
1. Add Kafka brokers (3-node cluster minimum)
2. Increase topic partitions (1 per 10 sensors)
3. Deploy multiple processor instances (consumer group)
4. Use TimescaleDB multi-node or Timescale Cloud
5. Add Redis for API caching
6. Deploy on Kubernetes with HPA

## Security Architecture (Production)

```
┌─────────────┐      TLS       ┌─────────────┐
│   Sensors   │ ─────────────▶ │    MQTT     │
│             │   + Client     │   Broker    │
│             │   Certs        │             │
└─────────────┘                └─────────────┘

┌─────────────┐      mTLS      ┌─────────────┐
│   Kafka     │ ─────────────▶ │   Kafka     │
│   Connect   │   + SASL       │   Brokers   │
└─────────────┘                └─────────────┘

┌─────────────┐     OAuth2     ┌─────────────┐
│   Clients   │ ─────────────▶ │    API      │
│             │   + JWT        │   Gateway   │
└─────────────┘                └─────────────┘
```

Current implementation uses plain authentication for development simplicity.
Production would add:
- TLS termination at ingress
- SASL/SCRAM for Kafka
- OAuth2/OIDC for API
- Vault for secrets management
