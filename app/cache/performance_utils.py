"""
Debug timing utilities for tracking performance bottlenecks.
Tracks database operations, recursion depth, and method call times.
"""

import time
import functools
import logging
from typing import Dict, List, Optional, Any
from contextlib import contextmanager
from threading import local
from collections import defaultdict

from app.config import CustomLogger

logger = CustomLogger(__name__)
emoji = "⏱️ "
logger.set_emoji(emoji)

logger.setLevel(logging.DEBUG)


class PerformanceTracker:
    """Thread-safe performance tracking for method calls."""

    def __init__(self):
        self._local = local()

    @property
    def call_stack(self) -> List[Dict[str, Any]]:
        """Get the current call stack for this thread."""
        if not hasattr(self._local, "call_stack"):
            self._local.call_stack = []
        return self._local.call_stack

    @property
    def timings(self) -> Dict[str, List[float]]:
        """Get timing data for this thread."""
        if not hasattr(self._local, "timings"):
            self._local.timings = defaultdict(list)
        return self._local.timings

    @property
    def db_operations(self) -> List[Dict[str, Any]]:
        """Get database operation tracking for this thread."""
        if not hasattr(self._local, "db_operations"):
            self._local.db_operations = []
        return self._local.db_operations

    def clear(self):
        """Clear all tracking data for current thread."""
        self._local.call_stack = []
        self._local.timings = defaultdict(list)
        self._local.db_operations = []
        self._local.cache_operations = []

    @property
    def cache_operations(self) -> List[Dict[str, Any]]:
        """Get cache operation tracking for this thread."""
        if not hasattr(self._local, "cache_operations"):
            self._local.cache_operations = []
        return self._local.cache_operations

    def get_current_depth(self) -> int:
        """Get current recursion depth."""
        return len(self.call_stack)

    def get_current_context(self) -> str:
        """Get current call context as a string."""
        if not self.call_stack:
            return "root"
        return " -> ".join([call["name"] for call in self.call_stack])

    @contextmanager
    def track_call(self, name: str, category: str = "method", **metadata):
        """Context manager to track a method call."""
        depth = self.get_current_depth()
        start_time = time.monotonic()

        call_info = {"name": name, "category": category, "depth": depth, "start_time": start_time, **metadata}

        self.call_stack.append(call_info)

        try:
            yield call_info
        finally:
            end_time = time.monotonic()
            duration = end_time - start_time

            # Pop from call stack
            if self.call_stack:
                self.call_stack.pop()

            # Record timing
            self.timings[name].append(duration)

            # # Log timing info
            # indent = "  " * depth

            # if category == "db":
            #     logger.debug(f"{indent}🗄️  DB {name}: {duration:.4f}s (depth: {depth})")
            # elif category == "recursive":
            #     logger.debug(f"{indent}🔄 REC {name}: {duration:.4f}s (depth: {depth})")
            # else:
            #     logger.debug(f"{indent}⚡ {name}: {duration:.4f}s (depth: {depth})")

    def track_db_operation(self, operation: str, collection: str, query_info: str = ""):
        """Track a database operation."""
        self.db_operations.append(
            {
                "operation": operation,
                "collection": collection,
                "query_info": query_info,
                "timestamp": time.monotonic(),
                "depth": self.get_current_depth(),
                "context": self.get_current_context(),
            }
        )

    def get_summary(self) -> Dict[str, Any]:
        """Get performance summary for current thread."""
        total_calls = sum(len(times) for times in self.timings.values())
        total_time = sum(sum(times) for times in self.timings.values())

        # Calculate per-method stats
        method_stats = {}
        for method, times in self.timings.items():
            method_stats[method] = {
                "calls": len(times),
                "total_time": sum(times),
                "avg_time": sum(times) / len(times),
                "min_time": min(times),
                "max_time": max(times),
            }

        # Group DB operations by collection
        db_stats = defaultdict(int)
        for op in self.db_operations:
            db_stats[f"{op['collection']}.{op['operation']}"] += 1

        return {
            "total_calls": total_calls,
            "total_time": total_time,
            "method_stats": dict(method_stats),
            "db_operations": dict(db_stats),
            "db_operation_count": len(self.db_operations),
        }

    def print_summary(self, title: str = "Performance Summary"):
        """Print a formatted performance summary."""
        summary = self.get_summary()
        logger.debug("", indent=4)
        logger.debug(f"Total calls: {summary['total_calls']}", indent=4)
        logger.debug(f"Total time: {summary['total_time']:.4f}s", indent=4)
        logger.debug(f"DB operations: {summary['db_operation_count']}", indent=4)

        if summary["method_stats"]:
            logger.debug("", indent=4)
            logger.debug("Top methods by total time:", indent=4)
            sorted_methods = sorted(summary["method_stats"].items(), key=lambda x: x[1]["total_time"], reverse=True)

            for method, stats in sorted_methods[:10]:
                logger.debug(
                    f"\t{method}: {stats['total_time']:.4f}s "
                    f"({stats['calls']} calls, avg: {stats['avg_time']:.4f}s)",
                    indent=4,
                )

        if summary["db_operations"]:
            logger.debug("", indent=4)
            logger.debug("Database operations:", indent=4)
            for op, count in summary["db_operations"].items():
                logger.debug(f"\t{op}: {count} times", indent=4)
        logger.set_emoji("🎯 ")


# Global performance tracker
perf_tracker = PerformanceTracker()


def track_performance(name: Optional[str] = None, category: str = "method", **metadata):
    """Decorator to track method performance."""

    def decorator(func):
        method_name = name or f"{func.__module__}.{func.__qualname__}"

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            with perf_tracker.track_call(method_name, category, **metadata):
                return func(*args, **kwargs)

        return wrapper

    return decorator


def track_db_operation(operation: str):
    """Decorator to track database operations."""

    def decorator(func):
        @functools.wraps(func)
        def wrapper(self, *args, **kwargs):
            # Get collection name from the MongoDB Collection object
            collection = getattr(self, "collection", None)
            if collection is not None and hasattr(collection, "name"):
                collection_name = collection.name
            else:
                collection_name = "unknown"
            query_info = str(args[:2]) if args else ""  # First 2 args usually contain query info

            perf_tracker.track_db_operation(operation, collection_name, query_info)

            with perf_tracker.track_call(
                f"db.{collection_name}.{operation}", category="db", collection=collection_name, operation=operation
            ):
                return func(self, *args, **kwargs)

        return wrapper

    return decorator


def track_recursive_call(name: Optional[str] = None):
    """Decorator specifically for tracking recursive method calls."""

    def decorator(func):
        method_name = name or f"{func.__module__}.{func.__qualname__}"

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            with perf_tracker.track_call(method_name, category="recursive"):
                return func(*args, **kwargs)

        return wrapper

    return decorator


@contextmanager
def performance_session(title: str = "Performance Tracking", auto_print: bool = True):
    """Context manager for a complete performance tracking session with cache insights."""
    from .model_cache import model_cache_manager

    perf_tracker.clear()
    start_time = time.monotonic()

    try:
        yield perf_tracker
    finally:
        end_time = time.monotonic()
        session_time = end_time - start_time

        # Get final cache stats for cache size reporting
        final_cache_stats = model_cache_manager.get_cache_stats()

        if auto_print:
            logger.set_emoji("🎯 ")
            logger.debug(f"Session '{title}' completed in {session_time:.4f}s")
            logger.set_emoji("")

            # Calculate cache statistics from actual cache operations
            cache_ops = perf_tracker.cache_operations
            if cache_ops:
                hits = len([op for op in cache_ops if op["operation"] == "hit"])
                misses = len([op for op in cache_ops if op["operation"] == "miss"])
                total_cache_ops = hits + misses

                # Break down hits by cache level
                l1_hits = len([op for op in cache_ops if op["operation"] == "hit" and op["cache_level"] == "L1"])
                l2_hits = len([op for op in cache_ops if op["operation"] == "hit" and op["cache_level"] == "L2"])

                db_op_count = len(perf_tracker.db_operations)
                actual_hit_rate = (hits / max(1, total_cache_ops)) * 100

                logger.debug("=" * 60, indent=4)
                logger.debug("📊 Cache Performance:", indent=4)
                logger.debug(f"   • Session Cache Lookups: {total_cache_ops}", indent=4)
                logger.debug(f"   • Session Cache Hits: {hits} (L1: {l1_hits}, L2: {l2_hits})", indent=4)
                logger.debug(f"   • Session Cache Misses: {misses}", indent=4)
                logger.debug(f"   • Database Operations: {db_op_count}", indent=4)
                logger.debug(
                    f"   • Effective Hit Rate: {actual_hit_rate:.1f}% " f"({hits}/{total_cache_ops} served from cache)",
                    indent=4,
                )
                logger.debug(f"   • L1 Cache Size: {final_cache_stats.get('l1_size', 0)} entries", indent=4)

                if actual_hit_rate < 50:
                    logger.debug("⚠️  Low cache hit rate - consider caching strategy", indent=4)
                elif actual_hit_rate > 80:
                    logger.debug("🚀 Excellent cache performance!", indent=4)
            else:
                logger.debug("📊 No cache operations detected", indent=4)

            perf_tracker.print_summary(title)
            logger.debug(f"{'='*25} *{session_time:.4f}s* {'='*25}")
            logger.set_emoji(emoji)


# Convenience function for quick timing
@contextmanager
def time_it(name: str):
    """Simple context manager for timing code blocks."""
    start_time = time.monotonic()
    logger.debug(f"*Starting:* {name}")

    try:
        yield
    finally:
        end_time = time.monotonic()
        duration = end_time - start_time
        logger.debug(f"*Completed:* {name}: {duration:.4f}s")
