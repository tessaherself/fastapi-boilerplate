"""
Advanced cache manager with model support and repository integration.
Uses cachetools.TTLCache for L1 and Redis for L2 with pickle serialization.
"""

import pickle
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from typing import Any, Optional

from cachetools import TTLCache

from app.config import CustomLogger, ObjectId

from .redis_base import basic_cache

logger = CustomLogger(__name__)
logger.set_emoji("🧱 ")


class SimpleTTLCache:
    """Simple thread-safe TTL cache wrapper using cachetools.TTLCache."""

    def __init__(self, maxsize: int = 1000, ttl: int = 300):
        self._cache = TTLCache(maxsize=maxsize, ttl=ttl)
        self._lock = Lock()

    def get(self, key: str) -> Optional[Any]:
        """Get value from cache."""
        with self._lock:
            return self._cache.get(key)

    def set(self, key: str, value: Any) -> bool:
        """Set value in cache."""
        with self._lock:
            self._cache[key] = value
            return True

    def delete(self, key: str) -> bool:
        """Delete a key from cache."""
        with self._lock:
            if key in self._cache:
                del self._cache[key]
                return True
            return False

    def clear(self) -> None:
        """Clear all cache data."""
        with self._lock:
            self._cache.clear()

    def size(self) -> int:
        """Get cache size."""
        with self._lock:
            return len(self._cache)


class ModelCacheManager:
    """Hybrid cache manager with cachetools.TTLCache for L1 and Redis for L2.

    Uses pickle for serialization (cleaner and more reliable than JSON).
    - L1: TTLCache (in-memory, auto-expiring)
    - L2: Redis (persistent, longer TTL)
    """

    def __init__(
        self, memory_ttl: int = 300, redis_ttl: int = 3600, cache_maxsize: int = 1000
    ):
        self.memory_cache = SimpleTTLCache(maxsize=cache_maxsize, ttl=memory_ttl)
        self.redis_cache = basic_cache
        self.default_redis_expiry = redis_ttl
        # Thread pool for async L2 cache writes
        self._l2_write_executor = ThreadPoolExecutor(
            max_workers=2, thread_name_prefix="L2CacheWrite"
        )
        # Cache statistics tracking
        self.l1_hits = 0
        self.l1_misses = 0
        self.l2_hits = 0
        self.l2_misses = 0

    def _record_cache_operation(self, operation: str, level: str) -> None:
        """Record cache operation to performance tracker for visibility."""
        try:
            from .performance_utils import perf_tracker

            perf_tracker.cache_operations.append(
                {
                    "operation": operation,
                    "cache_level": level,
                    "timestamp": time.time(),
                }
            )
        except Exception:
            # Silently fail if perf_tracker is not available or there's an import error
            pass

    def _serialize_key_part(self, key: Any) -> str:
        """Convert key types to string for cache storage."""
        if isinstance(key, ObjectId):
            return str(key)
        return str(key)

    def _serialize_value(self, value: Any) -> Optional[bytes]:
        """Serialize value using pickle (works with any Python object).

        Returns None if the value cannot be pickled (e.g., local classes),
        which signals to skip L2 caching for this value.
        """
        try:
            return pickle.dumps(value)
        except Exception as e:
            logger.debug(
                f"Cannot pickle value of type {type(value).__name__}: {e}. "
                f"L2 caching skipped for this value."
            )
            return None

    def _deserialize_value(self, value: bytes) -> Any:
        """Deserialize value using pickle."""
        if value is None:
            return None
        try:
            return pickle.loads(value)
        except Exception as e:
            logger.error(f"Failed to deserialize value: {e}")
            return None

    def get_cache_key(self, collection_name: str, operation: str, **kwargs) -> str:
        """Generate a consistent cache key."""
        key_parts = [collection_name, operation]
        for k, v in sorted(kwargs.items()):
            key_parts.append(f"{k}:{self._serialize_key_part(v)}")
        return ":".join(key_parts)

    def _write_to_l2_async(self, key: str, value: Any, expiry: Optional[int] = None):
        """Asynchronously write to L2 (Redis) cache using pickle.

        Gracefully skips L2 caching if the value cannot be pickled.
        """
        try:
            serialized = self._serialize_value(value)
            # If serialization failed (returned None), skip L2 caching
            if serialized is None:
                logger.debug(f"🟦 L2 cache SKIPPED (unpickleable) for {key}")
                return

            success = self.redis_cache.set(
                key, serialized, expiry or self.default_redis_expiry
            )
            if success:
                logger.debug(f"🟦 L2 async write SUCCESS for {key}")
            else:
                logger.warning(f"🟦 L2 async write FAILED for {key}")
        except Exception as e:
            logger.error(f"Failed to cache in L2 for key {key}: {e}")

    def set_model(self, key: str, value: Any, expiry: Optional[int] = None) -> bool:
        """Set a model value in hybrid cache (L1 sync + L2 async)."""
        success_l1 = False

        try:
            # L1: Store in memory cache synchronously
            success_l1 = self.memory_cache.set(key, value)
            logger.debug(f"🟢 L1 sync write SUCCESS for {key}")
        except Exception as e:
            logger.error(f"Failed to cache in L1 for key {key}: {e}")

        # L2: Store in Redis async
        try:
            self._l2_write_executor.submit(self._write_to_l2_async, key, value, expiry)
            logger.debug(f"🟦 L2 async write QUEUED for {key}")
        except Exception as e:
            logger.error(f"Failed to queue L2 cache write for key {key}: {e}")

        return success_l1

    def get_model(self, key: str, model_class: Optional[type] = None) -> Optional[Any]:
        """Get a model value from hybrid cache (L1 first, then L2).

        Args:
            key: Cache key
            model_class: Optional model class for deserialization (for backward compatibility,
                        pickle handles deserialization automatically)

        Returns:
            Cached model or None if not found
        """
        # Try L1 cache first (fastest)
        try:
            value = self.memory_cache.get(key)
            if value is not None:
                self.l1_hits += 1
                logger.debug(f"🟢 L1 cache HIT for {key}")
                # Record cache hit to performance tracker
                self._record_cache_operation("hit", "L1")
                return value
        except Exception as e:
            logger.error(f"Failed to retrieve from L1 cache for key {key}: {e}")

        # Try L2 cache (Redis) as fallback
        try:
            serialized_value = self.redis_cache.get(key)
            if serialized_value is not None:
                deserialized_value = self._deserialize_value(serialized_value)
                self.l2_hits += 1
                logger.debug(f"🟡 L2 cache HIT for {key}")
                # Record cache hit to performance tracker
                self._record_cache_operation("hit", "L2")

                # Promote to L1 cache for faster future access
                if deserialized_value is not None:
                    try:
                        self.memory_cache.set(key, deserialized_value)
                        logger.debug(f"Promoted key to L1 cache: {key}")
                    except Exception as e:
                        logger.error(f"Failed to promote key to L1: {key} - {e}")

                return deserialized_value
        except Exception as e:
            logger.error(f"Failed to retrieve from L2 cache for key {key}: {e}")

        self.l1_misses += 1
        logger.debug(f"🔴 Cache MISS (L1+L2) for {key}")
        # Record cache miss to performance tracker
        self._record_cache_operation("miss", "hybrid")
        return None

    def delete_key(self, key: str) -> bool:
        """Delete a value from both L1 and L2 caches."""
        l1_success = l2_success = False

        try:
            l1_success = self.memory_cache.delete(key)
            if l1_success:
                logger.debug(f"Deleted from L1 cache key: {key}")
        except Exception as e:
            logger.error(f"Failed to delete from L1 cache key {key}: {e}")

        try:
            l2_success = self.redis_cache.delete(key)
            if l2_success:
                logger.debug(f"Deleted from L2 cache key: {key}")
        except Exception as e:
            logger.error(f"Failed to delete from L2 cache key {key}: {e}")

        return l1_success or l2_success

    def invalidate_pattern(self, pattern: str) -> int:
        """Invalidate all keys matching a pattern in L2 cache and clear L1."""
        try:
            self.memory_cache.clear()
            logger.debug("Cleared entire L1 cache due to pattern invalidation")

            result = self.redis_cache.invalidate_pattern(pattern)
            logger.debug(
                f"Invalidated {result} L2 cache keys matching pattern: {pattern}"
            )
            return result
        except Exception as e:
            logger.error(f"Failed to invalidate cache pattern {pattern}: {e}")
            return 0

    def clear_all_caches(self) -> bool:
        """Clear both L1 and L2 caches completely."""
        l1_success = l2_success = False

        try:
            self.memory_cache.clear()
            l1_success = True
            logger.info("✅ L1 cache cleared successfully")
        except Exception as e:
            logger.error(f"Failed to clear L1 cache: {e}")

        try:
            l2_success = self.redis_cache.clear_all_cache()
            if l2_success:
                logger.info("✅ L2 (Redis) cache cleared successfully")
            else:
                logger.warning("⚠️ L2 cache clear returned False")
        except Exception as e:
            logger.error(f"Failed to clear L2 cache: {e}")

        return l1_success and l2_success

    def get_detailed_cache_info(self) -> dict:
        """Get detailed cache statistics for both L1 and L2."""
        return {
            "cache_strategy": "hybrid_l1_l2",
            "l1_size": self.memory_cache.size(),
            "l1_maxsize": self.memory_cache._cache.maxsize,
            "l1_ttl": self.memory_cache._cache.ttl,
            "l2_type": "redis",
            "l2_ttl": self.default_redis_expiry,
        }

    def get_cache_stats(self) -> dict:
        """Get cache statistics (alias for get_detailed_cache_info for compatibility)."""
        info = self.get_detailed_cache_info()
        info.update(
            {
                "l1_hits": self.l1_hits,
                "l1_misses": self.l1_misses,
                "l2_hits": self.l2_hits,
                "l2_misses": self.l2_misses,
            }
        )
        return info

    def cache_function(self, ttl: Optional[int] = None) -> callable:
        """Decorator to cache function results using hybrid cache."""

        def decorator(func):
            def wrapper(*args, **kwargs):
                # Create a cache key based on function name and arguments
                key_parts = [func.__module__, func.__name__]
                key_parts.extend([str(arg) for arg in args])
                for k, v in sorted(kwargs.items()):
                    key_parts.append(f"{k}:{str(v)}")
                cache_key = ":".join(key_parts)

                # Try to get from cache
                cached_result = self.get_model(cache_key)
                if cached_result is not None:
                    return cached_result

                # Call the actual function
                result = func(*args, **kwargs)

                # Store in cache
                self.set_model(cache_key, result, expiry=ttl)

                return result

            return wrapper

        return decorator

    def shutdown(self):
        """Shutdown the async L2 write thread pool."""
        if hasattr(self, "_l2_write_executor"):
            self._l2_write_executor.shutdown(wait=True)
            logger.debug("L2 async write thread pool shutdown completed")

    def __del__(self):
        """Ensure thread pool is cleaned up on deletion."""
        try:
            self.shutdown()
        except Exception:
            pass  # Ignore errors during cleanup


# Global cache manager instance
model_cache_manager = ModelCacheManager()
