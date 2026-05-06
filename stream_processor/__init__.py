"""
Stream Processor Package

Consumes sensor readings from Kafka, processes them with rolling statistics
and anomaly detection, then writes to TimescaleDB.
"""

__version__ = "1.0.0"
