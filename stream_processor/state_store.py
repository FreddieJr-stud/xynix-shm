"""
Redis-backed state store for stream processor persistence.

Stores per-sensor rolling window state (1h/24h readings) in Redis
so state survives processor restarts. Falls back to in-memory-only
if Redis is unavailable.
"""

import json
import logging
import os
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from collections import defaultdict

logger = logging.getLogger(__name__)

REDIS_HOST = os.getenv("REDIS_HOST", "redis")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_STATE_TTL_SEC = int(os.getenv("REDIS_STATE_TTL_SEC", 86400 * 7))  # 7 days


class StateStore:
    """Interface for persisting sensor rolling-window state."""

    def get_state(self, sensor_id: str) -> Optional[Dict]:
        """Retrieve state for a sensor, or None."""
        raise NotImplementedError

    def set_state(self, sensor_id: str, state: Dict) -> None:
        """Persist state for a sensor."""
        raise NotImplementedError

    def delete_state(self, sensor_id: str) -> None:
        """Remove state for a sensor."""
        raise NotImplementedError

    def health_check(self) -> bool:
        """Check if the store is available."""
        raise NotImplementedError


class MemoryStateStore(StateStore):
    """In-memory-only state store (fallback when Redis is unavailable)."""

    def __init__(self):
        self._store: Dict[str, Dict] = {}

    def get_state(self, sensor_id: str) -> Optional[Dict]:
        return self._store.get(sensor_id)

    def set_state(self, sensor_id: str, state: Dict) -> None:
        self._store[sensor_id] = state

    def delete_state(self, sensor_id: str) -> None:
        self._store.pop(sensor_id, None)

    def health_check(self) -> bool:
        return True


class RedisStateStore(StateStore):
    """Redis-backed state store with JSON serialization and TTL."""

    def __init__(self, host: str = None, port: int = None, ttl_sec: int = None):
        self.host = host or REDIS_HOST
        self.port = port or REDIS_PORT
        self.ttl_sec = ttl_sec or REDIS_STATE_TTL_SEC
        self._redis = None
        self._connected = False

    def _ensure_connected(self) -> bool:
        if self._connected and self._redis:
            return True
        try:
            import redis
            self._redis = redis.Redis(
                host=self.host,
                port=self.port,
                decode_responses=True,
                socket_connect_timeout=3,
                socket_timeout=3,
            )
            self._redis.ping()
            self._connected = True
            return True
        except Exception as e:
            logger.warning(f"Redis unavailable ({e}), falling back to in-memory state")
            self._connected = False
            return False

    def get_state(self, sensor_id: str) -> Optional[Dict]:
        if not self._ensure_connected():
            return None
        try:
            key = f"shm:sensor:{sensor_id}:state"
            raw = self._redis.get(key)
            if raw:
                return json.loads(raw)
        except Exception as e:
            logger.error(f"Redis get error for {sensor_id}: {e}")
        return None

    def set_state(self, sensor_id: str, state: Dict) -> None:
        if not self._ensure_connected():
            return
        try:
            key = f"shm:sensor:{sensor_id}:state"
            self._redis.setex(key, self.ttl_sec, json.dumps(state))
        except Exception as e:
            logger.error(f"Redis set error for {sensor_id}: {e}")

    def delete_state(self, sensor_id: str) -> None:
        if not self._ensure_connected():
            return
        try:
            key = f"shm:sensor:{sensor_id}:state"
            self._redis.delete(key)
        except Exception as e:
            logger.error(f"Redis delete error for {sensor_id}: {e}")

    def health_check(self) -> bool:
        return self._ensure_connected()


def create_state_store() -> Tuple[StateStore, bool]:
    """Factory: create the best available state store.

    Returns (store, using_redis) tuple.
    """
    try:
        import redis
        store = RedisStateStore()
        if store.health_check():
            logger.info("Using Redis for state persistence")
            return store, True
    except ImportError:
        logger.info("redis-py not installed, using in-memory state store")
    except Exception:
        pass

    logger.info("Using in-memory state store (no Redis)")
    return MemoryStateStore(), False


def sensor_state_to_dict(
    readings_1h: List[float],
    readings_24h: List[float],
    last_reading_time: Optional[datetime],
    last_degradation: Optional[float],
    zone: str,
) -> Dict:
    """Serialize sensor state to a JSON-compatible dict."""
    return {
        "readings_1h": readings_1h,
        "readings_24h": readings_24h,
        "last_reading_time": last_reading_time.isoformat() if last_reading_time else None,
        "last_degradation": last_degradation,
        "zone": zone,
    }


def dict_to_sensor_state(data: Dict) -> Tuple[
    List[float], List[float], Optional[datetime], Optional[float], str
]:
    """Deserialize sensor state from a dict."""
    readings_1h = data.get("readings_1h", [])
    readings_24h = data.get("readings_24h", [])
    lrt = data.get("last_reading_time")
    last_reading_time = datetime.fromisoformat(lrt) if lrt else None
    last_degradation = data.get("last_degradation")
    zone = data.get("zone", "Unknown")
    return readings_1h, readings_24h, last_reading_time, last_degradation, zone
