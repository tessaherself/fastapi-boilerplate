"""
Cache package initialization.
"""

from .redis_base import redis_connection, basic_cache
from .model_cache import ModelCacheManager, model_cache_manager
from .performance_utils import (
    perf_tracker,
    track_performance,
    track_db_operation,
    track_recursive_call,
    performance_session,
    time_it,
    PerformanceTracker,
)


def clear_all_caches() -> bool:
    """Convenience function to clear all application caches."""
    return model_cache_manager.clear_all_caches()


def get_cache_info() -> dict:
    """Convenience function to get detailed cache information."""
    return model_cache_manager.get_detailed_cache_info()


__all__ = [
    "redis_connection",
    "basic_cache",
    "ModelCacheManager",
    "model_cache_manager",
    "clear_all_caches",
    "get_cache_info",
    "perf_tracker",
    "track_performance",
    "track_db_operation",
    "track_recursive_call",
    "performance_session",
    "time_it",
    "PerformanceTracker",
]
