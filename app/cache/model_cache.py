"""
Advanced cache manager with model support and repository integration.
Supports hybrid caching: L1 (in-memory) + L2 (Redis) for optimal performance.
"""

import json
import time
from functools import lru_cache
from threading import Lock
from typing import Optional, Any, Dict
from concurrent.futures import ThreadPoolExecutor

from pydantic import BaseModel


from .redis_base import basic_cache


from app.config import CustomLogger, ObjectId


logger = CustomLogger(__name__)
logger.set_emoji("🧱 ")


class EnhancedLRUCache:
    """LRU cache wrapper with TTL and invalidation support.

    Combines the speed of functools.lru_cache with TTL and manual invalidation.
    Uses a separate metadata dict to track expiration and invalidation status.
    """

    def __init__(self, maxsize: int = 1000, default_ttl: int = 300):
        self.maxsize = maxsize
        self.default_ttl = default_ttl
        self._lock = Lock()

        # Metadata tracking - LRU cache with same maxsize for perfect alignment
        @lru_cache(maxsize=maxsize)
        def _metadata_get(key: str):
            return self._metadata_storage.get(key)

        self._metadata_get = _metadata_get
        self._metadata_storage: Dict[str, Dict[str, Any]] = {}

        # Create the actual LRU cache function for values
        @lru_cache(maxsize=maxsize)
        def _lru_get(key: str):
            """Internal LRU cached function."""
            return self._storage.get(key)

        self._lru_get = _lru_get
        self._storage: Dict[str, Any] = {}

    def get(self, key: str) -> Optional[Any]:
        """Get value from cache, checking TTL. No metadata = cache miss."""
        # Check metadata first (this will also be LRU cached!)
        metadata = self._metadata_get(key)
        if not metadata:
            # Still call _lru_get to ensure miss statistics are tracked
            self._lru_get(key)  # This will be a miss and increment miss counter
            return None  # No metadata = not in cache

        # Check TTL
        if time.time() > metadata["expires_at"]:
            # Expired - remove from both storages
            with self._lock:
                self._metadata_storage.pop(key, None)
                self._storage.pop(key, None)
            # Clear LRU caches to reflect changes
            self._metadata_get.cache_clear()
            self._lru_get.cache_clear()
            return None

        # Get from LRU cache (this is the fast part)
        return self._lru_get(key)

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """Set value in cache with TTL."""
        ttl_to_use = ttl or self.default_ttl
        expires_at = time.time() + ttl_to_use

        with self._lock:
            # Check if we need to evict old entries to stay within maxsize
            if len(self._storage) >= self.maxsize and key not in self._storage:
                # Find the oldest key to evict (simple FIFO approximation)
                if self._metadata_storage:
                    oldest_key = min(
                        self._metadata_storage.keys(), key=lambda k: self._metadata_storage[k].get("created_at", 0)
                    )
                    self._storage.pop(oldest_key, None)
                    self._metadata_storage.pop(oldest_key, None)  # Store the actual value and metadata
            self._storage[key] = value
            self._metadata_storage[key] = {"expires_at": expires_at, "created_at": time.time()}

        # Clear LRU caches to pick up new values (only when needed)
        self._lru_get.cache_clear()
        self._metadata_get.cache_clear()
        return True

    def delete(self, key: str) -> bool:
        """Manually delete a key."""
        with self._lock:
            existed = key in self._metadata_storage
            self._metadata_storage.pop(key, None)
            self._storage.pop(key, None)

        if existed:
            # Clear LRU caches to reflect deletion
            self._lru_get.cache_clear()
            self._metadata_get.cache_clear()

        return existed

    def clear(self) -> None:
        """Clear all cache data."""
        with self._lock:
            self._metadata_storage.clear()
            self._storage.clear()

        self._lru_get.cache_clear()
        self._metadata_get.cache_clear()

    def cleanup_expired(self) -> int:
        """Remove expired entries. Returns count of removed items."""
        expired_keys = []
        current_time = time.time()

        with self._lock:
            for key, metadata in self._metadata_storage.items():
                if current_time > metadata["expires_at"]:
                    expired_keys.append(key)

            for key in expired_keys:
                self._metadata_storage.pop(key, None)
                self._storage.pop(key, None)

        if expired_keys:
            self._lru_get.cache_clear()
            self._metadata_get.cache_clear()

        return len(expired_keys)

    def size(self) -> int:
        """Get cache size (entries with metadata)."""
        with self._lock:
            return len(self._metadata_storage)

    def get_cache_info(self) -> dict:
        """Get LRU cache statistics."""
        value_info = self._lru_get.cache_info()
        metadata_info = self._metadata_get.cache_info()

        with self._lock:
            return {
                "value_hits": value_info.hits,
                "value_misses": value_info.misses,
                "metadata_hits": metadata_info.hits,
                "metadata_misses": metadata_info.misses,
                "maxsize": value_info.maxsize,
                "value_currsize": value_info.currsize,
                "metadata_currsize": metadata_info.currsize,
                "active_entries": len(self._metadata_storage),
            }


class InMemoryCacheEntry:
    """Entry for in-memory cache with expiration."""

    def __init__(self, value: Any, expires_at: float):
        self.value = value
        self.expires_at = expires_at

    def is_expired(self) -> bool:
        return time.time() > self.expires_at


class InMemoryCache:
    """Thread-safe in-memory cache with TTL support."""

    def __init__(self, default_ttl: int = 300):  # 5 minutes default
        self._cache: Dict[str, InMemoryCacheEntry] = {}
        self._lock = Lock()
        self.default_ttl = default_ttl

    def get(self, key: str) -> Optional[Any]:
        with self._lock:
            entry = self._cache.get(key)
            if entry is None:
                return None

            if entry.is_expired():
                del self._cache[key]
                return None

            return entry.value

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        expires_at = time.time() + (ttl or self.default_ttl)
        with self._lock:
            self._cache[key] = InMemoryCacheEntry(value, expires_at)
            return True

    def delete(self, key: str) -> bool:
        with self._lock:
            return self._cache.pop(key, None) is not None

    def clear(self) -> None:
        with self._lock:
            self._cache.clear()

    def cleanup_expired(self) -> int:
        """Remove expired entries and return count of removed items."""
        expired_keys = []
        current_time = time.time()

        with self._lock:
            for key, entry in self._cache.items():
                if entry.expires_at < current_time:
                    expired_keys.append(key)

            for key in expired_keys:
                del self._cache[key]

        return len(expired_keys)

    def size(self) -> int:
        with self._lock:
            return len(self._cache)


class ModelCacheManager:
    """Advanced hybrid cache manager with Pydantic model support.

    Uses L1 (Enhanced LRU with TTL) + L2 (Redis) caching strategy:
    - L1: Ultra-fast LRU cache with TTL and invalidation, no serialization needed
    - L2: Redis cache, longer TTL (1 hour), requires serialization
    """

    def __init__(self, memory_ttl: int = 300, redis_ttl: int = 3600, lru_maxsize: int = 1000):
        self.memory_cache = EnhancedLRUCache(maxsize=lru_maxsize, default_ttl=memory_ttl)  # L1: Enhanced LRU
        self.redis_cache = basic_cache  # L2: Redis
        self.default_redis_expiry = redis_ttl  # 1 hour default
        self.default_memory_ttl = memory_ttl
        # Thread pool for async L2 cache writes
        self._l2_write_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="L2CacheWrite")

    def _serialize_key_part(self, key: Any) -> str:
        """Convert various key types to string for Redis storage."""

        if isinstance(key, ObjectId):
            return str(key)
        return str(key)

    def _serialize_model_value(self, value: Any) -> str:
        """Serialize model value for Redis storage."""
        if isinstance(value, BaseModel):
            # Use Pydantic's JSON mode for automatic serialization of ObjectIds, datetimes, etc.
            return json.dumps(value.model_dump(mode="json", by_alias=True))
        elif isinstance(value, list):
            # Serialize list of models or mixed content
            serialized_list = []
            for item in value:
                if isinstance(item, BaseModel):
                    serialized_list.append(item.model_dump(mode="json", by_alias=True))
                else:
                    serialized_list.append(item)
            return json.dumps(serialized_list)
        else:
            return json.dumps(value)

    def _deserialize_model_value(self, value: str, model_class: type = None) -> Any:
        """Deserialize value from Redis storage."""
        if value is None:
            return None

        try:
            data = json.loads(value)

            if model_class and isinstance(data, dict):
                # Single model instance
                return model_class(**data)
            elif model_class and isinstance(data, list):
                # List of model instances
                return [model_class(**item) if isinstance(item, dict) else item for item in data]
            else:
                return data
        except (json.JSONDecodeError, TypeError) as e:
            logger.error(f"Failed to deserialize Redis value: {e}")
            return None

    def get_cache_key(self, collection_name: str, operation: str, **kwargs) -> str:
        """Generate a consistent cache key for repository operations."""
        key_parts = [collection_name, operation]

        # Sort kwargs for consistent key generation
        for k, v in sorted(kwargs.items()):
            key_parts.append(f"{k}:{self._serialize_key_part(v)}")

        return ":".join(key_parts)

    def _write_to_l2_async(self, key: str, value: Any, expiry: Optional[int] = None):
        """Asynchronously write to L2 (Redis) cache."""
        import time

        try:
            start_time = time.perf_counter()
            serialized_value = self._serialize_model_value(value)
            success = self.redis_cache.set(key, serialized_value, expiry or self.default_redis_expiry)
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            if success:
                logger.debug(f"🟦 L2 async write SUCCESS for {key} ({elapsed_ms:.3f}ms)")
            else:
                logger.warning(f"🟦 L2 async write FAILED for {key} ({elapsed_ms:.3f}ms)")
        except Exception as e:
            logger.error(f"Failed to cache model in L2 for key {key}: {e}")

    def set_model(self, key: str, value: Any, expiry: Optional[int] = None) -> bool:
        """Set a model value in hybrid cache (L1 sync + L2 async)."""
        success_l1 = False

        try:
            # L1: Store in memory cache synchronously (no serialization needed, fast access)
            success_l1 = self.memory_cache.set(key, value, ttl=self.default_memory_ttl)
            logger.debug(f"🟢 L1 sync write SUCCESS for {key}")
        except Exception as e:
            logger.error(f"Failed to cache model in L1 for key {key}: {e}")

        # L2: Store in Redis cache asynchronously (non-blocking)
        try:
            self._l2_write_executor.submit(self._write_to_l2_async, key, value, expiry)
            logger.debug(f"🟦 L2 async write QUEUED for {key}")
        except Exception as e:
            logger.error(f"Failed to queue L2 cache write for key {key}: {e}")

        return success_l1  # Return immediately after L1 success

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

    def get_model(self, key: str, model_class: type = None) -> Optional[Any]:
        """Get a model value from hybrid cache (L1 first, then L2) with performance tracking."""
        import time
        from .performance_utils import perf_tracker

        start_time = time.perf_counter()

        # Try L1 cache first (fastest, no deserialization needed)
        try:
            value = self.memory_cache.get(key)
            if value is not None:
                elapsed_ms = (time.perf_counter() - start_time) * 1000
                logger.debug(f"🟢 L1 cache HIT for {key} ({elapsed_ms:.3f}ms)")

                # Track cache hit
                perf_tracker.cache_operations.append(
                    {"operation": "hit", "cache_level": "L1", "key": key, "timestamp": time.monotonic()}
                )

                return value
        except Exception as e:
            logger.error(f"Failed to retrieve from L1 cache for key {key}: {e}")

        # Try L2 cache (Redis) as fallback
        try:
            redis_start = time.perf_counter()
            serialized_value = self.redis_cache.get(key)
            if serialized_value is not None:
                redis_time_ms = (time.perf_counter() - redis_start) * 1000

                deserialized_value = self._deserialize_model_value(serialized_value, model_class)
                total_elapsed_ms = (time.perf_counter() - start_time) * 1000

                logger.debug(
                    f"🟡 L2 cache HIT for {key} " f"(Redis: {redis_time_ms:.3f}ms, Total: {total_elapsed_ms:.3f}ms)"
                )

                # Track L2 cache hit
                perf_tracker.cache_operations.append(
                    {"operation": "hit", "cache_level": "L2", "key": key, "timestamp": time.monotonic()}
                )

                # Promote to L1 cache for faster future access
                if deserialized_value is not None:
                    try:
                        self.memory_cache.set(key, deserialized_value, ttl=self.default_memory_ttl)
                        logger.debug(f"Promoted key to L1 cache: {key}")
                    except Exception as e:
                        logger.error(f"Failed to promote key to L1: {key} - {e}")

                return deserialized_value
        except Exception as e:
            logger.error(f"Failed to retrieve from L2 cache for key {key}: {e}")

        total_elapsed_ms = (time.perf_counter() - start_time) * 1000
        logger.debug(f"🔴 Cache MISS (L1+L2) for {key} ({total_elapsed_ms:.3f}ms)")

        # Track cache miss
        perf_tracker.cache_operations.append(
            {"operation": "miss", "cache_level": "both", "key": key, "timestamp": time.monotonic()}
        )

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
        """Invalidate all keys matching a pattern in L2 cache and clear L1 cache."""
        try:
            # For L1 cache, we clear everything since we don't have pattern matching
            # This is acceptable since L1 cache has short TTL anyway
            self.memory_cache.clear()
            logger.debug("Cleared entire L1 cache due to pattern invalidation")

            # For L2 cache, use the existing pattern invalidation
            result = self.redis_cache.invalidate_pattern(pattern)
            logger.debug(f"Invalidated {result} L2 cache keys matching pattern: {pattern}")
            return result
        except Exception as e:
            logger.error(f"Failed to invalidate cache pattern {pattern}: {e}")
            return 0

    def cleanup_expired_memory_cache(self) -> int:
        """Clean up expired entries from L1 cache. Returns count of removed items."""
        try:
            count = self.memory_cache.cleanup_expired()
            if count > 0:
                logger.debug(f"Cleaned up {count} expired entries from L1 cache")
            return count
        except Exception as e:
            logger.error(f"Failed to cleanup L1 cache: {e}")
            return 0

    def get_cache_stats(self) -> dict:
        """Get cache statistics for monitoring."""
        try:
            l1_stats = self.memory_cache.get_cache_info()
            hits = l1_stats.get("value_hits", 0)
            misses = l1_stats.get("value_misses", 0)
            total_ops = hits + misses
            hit_rate = hits / max(1, total_ops)

            l2_info = self.redis_cache.get_cache_info()

            return {
                "l1_size": self.memory_cache.size(),
                "l1_hits": hits,
                "l1_misses": misses,
                "l1_hit_rate": hit_rate,
                "l1_ttl": self.default_memory_ttl,
                "l2_size": l2_info.get("total_keys", 0),
                "l2_ttl": self.default_redis_expiry,
                "cache_strategy": "hybrid_l1_l2",
                "total_operations": total_ops,
                "redis_memory_usage": l2_info.get("memory_usage_human", "0B"),
            }
        except Exception as e:
            logger.error(f"Failed to get cache stats: {e}")
            return {}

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
        """Get detailed cache information for debugging."""
        try:
            l1_info = self.memory_cache.get_cache_info()
            l2_info = self.redis_cache.get_cache_info()

            return {
                "l1_cache": {
                    "size": self.memory_cache.size(),
                    "max_size": self.memory_cache.maxsize,
                    "ttl": self.default_memory_ttl,
                    "stats": l1_info,
                },
                "l2_cache": {"redis_info": l2_info, "ttl": self.default_redis_expiry},
                "cache_manager": {
                    "strategy": "hybrid_l1_l2",
                    "thread_pool_active": hasattr(self, "_l2_write_executor"),
                },
            }
        except Exception as e:
            logger.error(f"Failed to get detailed cache info: {e}")
            return {}

    # decorator for any function to cache its result based on args
    def cache_function(self, ttl: Optional[int] = None) -> callable:
        """
        Decorator to cache function results using hybrid cache.

        Example usage:
            @model_cache_manager.cache_function(ttl=600)
        """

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


# Global cache manager instance
model_cache_manager = ModelCacheManager()
