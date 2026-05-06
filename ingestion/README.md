# MQTT to Kafka Ingestion

This module configures the Kafka Connect MQTT Source Connector using the Lenses Stream Reactor connector.

## Architecture

```
ESP32 Sensors → MQTT (Mosquitto) → Kafka Connect → Kafka Topics
```

## Connector Configuration

The `mqtt-source-connector.json` file defines:

- **Source**: MQTT broker at `mosquitto:1883`
- **Topics**: Subscribes to `shm/#` (all structural health monitoring topics)
- **Destination**: Kafka topic `shm-readings-raw`
- **Converter**: JSON Simple Converter for message parsing

## Topic Structure

MQTT topics follow the pattern: `shm/{zone}/{sensor_id}/reading`

Examples:
- `shm/Zone-A/SHM-RW-001/reading`
- `shm/Zone-B/SHM-RW-025/reading`
- `shm/Zone-C/SHM-RW-040/reading`

## Manual Connector Registration

If the automatic registration fails, you can manually register the connector:

```bash
curl -X POST -H "Content-Type: application/json" \
  --data @ingestion/mqtt-source-connector.json \
  http://localhost:8083/connectors
```

## Checking Connector Status

```bash
# List all connectors
curl http://localhost:8083/connectors

# Check specific connector status
curl http://localhost:8083/connectors/mqtt-source-connector/status
```

## Troubleshooting

### Connector not starting
1. Check Kafka Connect logs: `docker logs shm-kafka-connect`
2. Verify MQTT broker is running: `docker logs shm-mosquitto`
3. Ensure topics are created: `docker exec shm-kafka kafka-topics --list --bootstrap-server localhost:9092`

### Messages not flowing
1. Verify MQTT subscription: Use a MQTT client to subscribe to `shm/#`
2. Check Kafka topic: `docker exec shm-kafka kafka-console-consumer --bootstrap-server localhost:9092 --topic shm-readings-raw --from-beginning`
