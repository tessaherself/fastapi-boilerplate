"""
Redis connection and basic cache utilities.
Minimal dependencies to avoid circular imports.
"""

import json
from typing import Optional, Any
from redis import Redis

from app.config import settings_file


class RedisConnection:
    """Manages Redis connection with minimal dependencies."""

    _instance = None
    _redis_client = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(RedisConnection, cls).__new__(cls)
        return cls._instance

    def get_client(self) -> Redis:
        """Get Redis client instance."""
        if self._redis_client is None:
            # Import here to avoid circular dependency
            try:
                from app.config import EnvironmentType

                redis_host = "localhost" if settings_file.CURRENT_ENVIRONMENT == EnvironmentType.LOCAL else "redis"
            except ImportError:
                # Fallback if settings not available
                redis_host = "localhost"

            self._redis_client = Redis(host=redis_host, port=6379, db=0, decode_responses=True)
        return self._redis_client


class BasicCacheManager:
    """Basic cache operations without model dependencies."""

    def __init__(self):
        self.redis_client = RedisConnection().get_client()
        self.default_expiry = 60 * 60  # 1 hour default

    def set(self, key: str, value: str, expiry: Optional[int] = None) -> bool:
        """Set a raw string value in cache."""
        try:
            result = self.redis_client.set(key, value)
            if expiry or self.default_expiry:
                self.redis_client.expire(key, expiry or self.default_expiry)
            return result
        except Exception:
            return False

    def get(self, key: str) -> Optional[str]:
        """Get a raw string value from cache."""
        try:
            return self.redis_client.get(key)
        except Exception:
            return None

    def delete(self, key: str) -> bool:
        """Delete a key from cache."""
        try:
            return self.redis_client.delete(key) > 0
        except Exception:
            return False

    def invalidate_pattern(self, pattern: str) -> int:
        """Invalidate all keys matching a pattern."""
        try:
            keys = self.redis_client.keys(pattern)
            if keys:
                return self.redis_client.delete(*keys)
            return 0
        except Exception:
            return 0

    def set_json(self, key: str, value: Any, expiry: Optional[int] = None) -> bool:
        """Set a JSON-serializable value in cache."""
        try:
            json_value = json.dumps(value)
            return self.set(key, json_value, expiry)
        except (TypeError, ValueError):
            return False

    def get_json(self, key: str) -> Optional[Any]:
        """Get and deserialize a JSON value from cache."""
        try:
            value = self.get(key)
            if value is None:
                return None
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return None

    def clear_all_cache(self) -> bool:
        """Clear all cache entries in the current Redis database."""
        try:
            self.redis_client.flushdb()
            return True
        except Exception:
            return False

    def get_cache_info(self) -> dict:
        """Get basic Redis cache information."""
        try:
            info = self.redis_client.info("memory")
            keyspace = self.redis_client.info("keyspace")
            return {
                "total_keys": self.redis_client.dbsize(),
                "memory_usage_bytes": info.get("used_memory", 0),
                "memory_usage_human": info.get("used_memory_human", "0B"),
                "keyspace_info": keyspace,
            }
        except Exception:
            return {"total_keys": 0, "memory_usage_bytes": 0, "memory_usage_human": "0B", "keyspace_info": {}}


# Global instances
redis_connection = RedisConnection()
basic_cache = BasicCacheManager()
