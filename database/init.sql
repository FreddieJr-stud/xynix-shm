-- =============================================================================
-- Smart City Structural Health Monitoring Platform
-- TimescaleDB Schema Initialization
-- =============================================================================

-- Enable TimescaleDB extension
CREATE EXTENSION IF NOT EXISTS timescaledb;

-- =============================================================================
-- DIMENSION TABLES
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Structures Table
-- Physical structures being monitored (river walls, bridges, etc.)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS structures (
    structure_id TEXT PRIMARY KEY,
    structure_type TEXT NOT NULL,
    zone TEXT NOT NULL,
    name TEXT,
    description TEXT,
    build_year INTEGER,
    last_inspection DATE,
    length_m DOUBLE PRECISION,
    material TEXT,
    risk_rating TEXT DEFAULT 'UNKNOWN',
    lat DOUBLE PRECISION,
    lon DOUBLE PRECISION,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_structures_zone ON structures(zone);
CREATE INDEX idx_structures_type ON structures(structure_type);
CREATE INDEX idx_structures_risk ON structures(risk_rating);

-- -----------------------------------------------------------------------------
-- Sensors Table
-- IoT sensor devices deployed on structures
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sensors (
    sensor_id TEXT PRIMARY KEY,
    structure_id TEXT REFERENCES structures(structure_id),
    zone TEXT NOT NULL,
    structure_type TEXT,
    name TEXT,
    description TEXT,
    lat DOUBLE PRECISION NOT NULL,
    lon DOUBLE PRECISION NOT NULL,
    install_date DATE,
    last_calibration DATE,
    firmware_version TEXT,
    status TEXT DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_sensors_zone ON sensors(zone);
CREATE INDEX idx_sensors_structure ON sensors(structure_id);
CREATE INDEX idx_sensors_status ON sensors(status);

-- =============================================================================
-- TIME-SERIES TABLES (Hypertables)
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Sensor Readings Table (Main Hypertable)
-- Raw sensor readings from the field
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sensor_readings (
    time TIMESTAMPTZ NOT NULL,
    sensor_id TEXT NOT NULL,
    zone TEXT NOT NULL,
    structure_id TEXT,
    lat DOUBLE PRECISION,
    lon DOUBLE PRECISION,
    reading_type TEXT DEFAULT 'SCHEDULED',

    -- Raw signal data
    sample_rate_hz INTEGER,
    duration_ms INTEGER,
    peak_amplitude DOUBLE PRECISION,
    rms_amplitude DOUBLE PRECISION,

    -- FFT analysis results
    dominant_freq_hz DOUBLE PRECISION,
    spectral_centroid DOUBLE PRECISION,
    spectral_rolloff DOUBLE PRECISION,
    frequency_bins JSONB,

    -- ML inference results
    model_version TEXT,
    degradation_pct DOUBLE PRECISION,
    confidence DOUBLE PRECISION,
    classification TEXT,
    anomaly_detected BOOLEAN DEFAULT FALSE,
    anomaly_score DOUBLE PRECISION,

    -- Device status
    battery_pct INTEGER,
    solar_charging BOOLEAN,
    internal_temp_c DOUBLE PRECISION,
    firmware_version TEXT,

    -- Processing metadata
    processed_at TIMESTAMPTZ,
    rolling_avg_1h DOUBLE PRECISION,
    rolling_avg_24h DOUBLE PRECISION
);

-- Convert to hypertable partitioned by time
SELECT create_hypertable('sensor_readings', 'time',
    chunk_time_interval => INTERVAL '1 day',
    if_not_exists => TRUE
);

-- Create indexes for common query patterns
CREATE INDEX idx_readings_sensor_time ON sensor_readings(sensor_id, time DESC);
CREATE INDEX idx_readings_zone_time ON sensor_readings(zone, time DESC);
CREATE INDEX idx_readings_classification ON sensor_readings(classification, time DESC);
CREATE INDEX idx_readings_anomaly ON sensor_readings(anomaly_detected, time DESC) WHERE anomaly_detected = TRUE;

-- -----------------------------------------------------------------------------
-- Alerts Table
-- System-generated alerts based on thresholds and anomalies
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS alerts (
    alert_id SERIAL PRIMARY KEY,
    time TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    sensor_id TEXT,
    zone TEXT,
    structure_id TEXT,
    alert_type TEXT NOT NULL,
    severity TEXT NOT NULL,
    title TEXT NOT NULL,
    message TEXT,
    reading_id TIMESTAMPTZ,  -- Reference to the reading that triggered the alert
    threshold_value DOUBLE PRECISION,
    actual_value DOUBLE PRECISION,
    acknowledged BOOLEAN DEFAULT FALSE,
    acknowledged_by TEXT,
    acknowledged_at TIMESTAMPTZ,
    resolved BOOLEAN DEFAULT FALSE,
    resolved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_alerts_time ON alerts(time DESC);
CREATE INDEX idx_alerts_sensor ON alerts(sensor_id, time DESC);
CREATE INDEX idx_alerts_zone ON alerts(zone, time DESC);
CREATE INDEX idx_alerts_severity ON alerts(severity, time DESC);
CREATE INDEX idx_alerts_acknowledged ON alerts(acknowledged, time DESC);
CREATE INDEX idx_alerts_type ON alerts(alert_type, time DESC);

-- =============================================================================
-- CONTINUOUS AGGREGATES
-- Automatic materialized views for efficient time-series queries
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Hourly Aggregates per Sensor
-- -----------------------------------------------------------------------------
CREATE MATERIALIZED VIEW IF NOT EXISTS sensor_hourly
WITH (timescaledb.continuous) AS
SELECT
    time_bucket('1 hour', time) AS bucket,
    sensor_id,
    zone,
    structure_id,
    AVG(degradation_pct) AS avg_degradation,
    MAX(degradation_pct) AS max_degradation,
    MIN(degradation_pct) AS min_degradation,
    STDDEV(degradation_pct) AS stddev_degradation,
    AVG(anomaly_score) AS avg_anomaly_score,
    MAX(anomaly_score) AS max_anomaly_score,
    COUNT(*) AS reading_count,
    SUM(CASE WHEN anomaly_detected THEN 1 ELSE 0 END) AS anomaly_count,
    AVG(battery_pct) AS avg_battery,
    MIN(battery_pct) AS min_battery,
    AVG(internal_temp_c) AS avg_temp,
    AVG(dominant_freq_hz) AS avg_dominant_freq,
    mode() WITHIN GROUP (ORDER BY classification) AS primary_classification
FROM sensor_readings
GROUP BY bucket, sensor_id, zone, structure_id
WITH NO DATA;

-- Refresh policy: refresh every 30 minutes, covering the last 2 hours
SELECT add_continuous_aggregate_policy('sensor_hourly',
    start_offset => INTERVAL '2 hours',
    end_offset => INTERVAL '30 minutes',
    schedule_interval => INTERVAL '30 minutes',
    if_not_exists => TRUE
);

-- -----------------------------------------------------------------------------
-- Daily Aggregates per Sensor
-- -----------------------------------------------------------------------------
CREATE MATERIALIZED VIEW IF NOT EXISTS sensor_daily
WITH (timescaledb.continuous) AS
SELECT
    time_bucket('1 day', time) AS bucket,
    sensor_id,
    zone,
    structure_id,
    AVG(degradation_pct) AS avg_degradation,
    MAX(degradation_pct) AS max_degradation,
    MIN(degradation_pct) AS min_degradation,
    STDDEV(degradation_pct) AS stddev_degradation,
    AVG(anomaly_score) AS avg_anomaly_score,
    MAX(anomaly_score) AS max_anomaly_score,
    COUNT(*) AS reading_count,
    SUM(CASE WHEN anomaly_detected THEN 1 ELSE 0 END) AS anomaly_count,
    AVG(battery_pct) AS avg_battery,
    MIN(battery_pct) AS min_battery,
    mode() WITHIN GROUP (ORDER BY classification) AS primary_classification
FROM sensor_readings
GROUP BY bucket, sensor_id, zone, structure_id
WITH NO DATA;

-- Refresh policy: refresh every 4 hours, covering the last 2 days
SELECT add_continuous_aggregate_policy('sensor_daily',
    start_offset => INTERVAL '2 days',
    end_offset => INTERVAL '4 hours',
    schedule_interval => INTERVAL '4 hours',
    if_not_exists => TRUE
);

-- -----------------------------------------------------------------------------
-- Hourly Aggregates per Zone
-- -----------------------------------------------------------------------------
CREATE MATERIALIZED VIEW IF NOT EXISTS zone_hourly
WITH (timescaledb.continuous) AS
SELECT
    time_bucket('1 hour', time) AS bucket,
    zone,
    AVG(degradation_pct) AS avg_degradation,
    MAX(degradation_pct) AS max_degradation,
    MIN(degradation_pct) AS min_degradation,
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY degradation_pct) AS median_degradation,
    PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY degradation_pct) AS p95_degradation,
    COUNT(DISTINCT sensor_id) AS active_sensors,
    COUNT(*) AS total_readings,
    SUM(CASE WHEN anomaly_detected THEN 1 ELSE 0 END) AS anomaly_count,
    AVG(anomaly_score) AS avg_anomaly_score,
    SUM(CASE WHEN classification = 'CRITICAL' THEN 1 ELSE 0 END) AS critical_count,
    SUM(CASE WHEN classification = 'SEVERE' THEN 1 ELSE 0 END) AS severe_count,
    SUM(CASE WHEN classification = 'MODERATE' THEN 1 ELSE 0 END) AS moderate_count,
    SUM(CASE WHEN classification = 'MINOR' THEN 1 ELSE 0 END) AS minor_count,
    SUM(CASE WHEN classification = 'HEALTHY' THEN 1 ELSE 0 END) AS healthy_count
FROM sensor_readings
GROUP BY bucket, zone
WITH NO DATA;

SELECT add_continuous_aggregate_policy('zone_hourly',
    start_offset => INTERVAL '2 hours',
    end_offset => INTERVAL '30 minutes',
    schedule_interval => INTERVAL '30 minutes',
    if_not_exists => TRUE
);

-- =============================================================================
-- RETENTION POLICIES
-- Automatic data lifecycle management
-- =============================================================================

-- Raw readings: keep for 90 days
SELECT add_retention_policy('sensor_readings', INTERVAL '90 days', if_not_exists => TRUE);

-- Note: Continuous aggregates don't support retention policies directly
-- They will automatically exclude data that falls outside the raw data retention

-- =============================================================================
-- HELPER FUNCTIONS
-- =============================================================================

-- Function to get the latest reading for each sensor
CREATE OR REPLACE FUNCTION get_latest_sensor_readings()
RETURNS TABLE (
    sensor_id TEXT,
    zone TEXT,
    time TIMESTAMPTZ,
    degradation_pct DOUBLE PRECISION,
    classification TEXT,
    battery_pct INTEGER,
    anomaly_detected BOOLEAN
) AS $$
    SELECT DISTINCT ON (sr.sensor_id)
        sr.sensor_id,
        sr.zone,
        sr.time,
        sr.degradation_pct,
        sr.classification,
        sr.battery_pct,
        sr.anomaly_detected
    FROM sensor_readings sr
    ORDER BY sr.sensor_id, sr.time DESC;
$$ LANGUAGE SQL STABLE;

-- Function to calculate zone health score
CREATE OR REPLACE FUNCTION get_zone_health(zone_name TEXT)
RETURNS TABLE (
    zone TEXT,
    avg_degradation DOUBLE PRECISION,
    worst_sensor TEXT,
    worst_degradation DOUBLE PRECISION,
    total_sensors INTEGER,
    healthy_count INTEGER,
    at_risk_count INTEGER
) AS $$
    WITH latest AS (
        SELECT * FROM get_latest_sensor_readings() WHERE zone = zone_name
    ),
    stats AS (
        SELECT
            zone_name as zone,
            AVG(degradation_pct) as avg_degradation,
            COUNT(*)::INTEGER as total_sensors,
            SUM(CASE WHEN classification = 'HEALTHY' THEN 1 ELSE 0 END)::INTEGER as healthy_count,
            SUM(CASE WHEN classification IN ('SEVERE', 'CRITICAL') THEN 1 ELSE 0 END)::INTEGER as at_risk_count
        FROM latest
    ),
    worst AS (
        SELECT sensor_id, degradation_pct
        FROM latest
        ORDER BY degradation_pct DESC
        LIMIT 1
    )
    SELECT
        stats.zone,
        stats.avg_degradation,
        worst.sensor_id,
        worst.degradation_pct,
        stats.total_sensors,
        stats.healthy_count,
        stats.at_risk_count
    FROM stats, worst;
$$ LANGUAGE SQL STABLE;

-- =============================================================================
-- GRANT PERMISSIONS
-- =============================================================================

-- Grant permissions to the application user (if different from owner)
-- GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO shm_app;
-- GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO shm_app;
