"""
Performance Profiling Utilities

Simple timing decorators and context managers for identifying bottlenecks.
"""

import time
import functools
from typing import Callable, Any
from contextlib import contextmanager


def timed(label: str = None, log_fn: Callable = print):
    """
    Decorator to time function execution.

    Usage:
        @timed("My function")
        def slow_function():
            time.sleep(1)

        # Output: [PERF] My function: 1.00s
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            name = label or func.__name__
            start = time.time()
            try:
                result = func(*args, **kwargs)
                return result
            finally:
                elapsed = time.time() - start
                log_fn(f"[PERF] {name}: {elapsed:.2f}s")

        return wrapper

    return decorator


@contextmanager
def timer(label: str, log_fn: Callable = print):
    """
    Context manager for timing code blocks.

    Usage:
        with timer("Data loading"):
            data = load_large_file()

        # Output: [PERF] Data loading: 2.34s
    """
    start = time.time()
    try:
        yield
    finally:
        elapsed = time.time() - start
        log_fn(f"[PERF] {label}: {elapsed:.2f}s")


class PerformanceTracker:
    """
    Track cumulative timing across multiple operations.

    Usage:
        tracker = PerformanceTracker()

        with tracker.track("embeddings"):
            compute_embeddings()

        with tracker.track("embeddings"):
            compute_more_embeddings()

        tracker.report()
        # Output:
        # embeddings: 3 calls, 4.56s total, 1.52s avg
    """

    def __init__(self):
        self.timings = {}
        self.counts = {}

    @contextmanager
    def track(self, label: str):
        """Track timing for a labeled operation."""
        start = time.time()
        try:
            yield
        finally:
            elapsed = time.time() - start

            if label not in self.timings:
                self.timings[label] = 0.0
                self.counts[label] = 0

            self.timings[label] += elapsed
            self.counts[label] += 1

    def report(self, log_fn: Callable = print):
        """Print performance report."""
        log_fn("\n" + "=" * 60)
        log_fn("PERFORMANCE REPORT")
        log_fn("=" * 60)

        if not self.timings:
            log_fn("No timings recorded")
            return

        # Sort by total time descending
        sorted_items = sorted(self.timings.items(), key=lambda x: x[1], reverse=True)

        for label, total_time in sorted_items:
            count = self.counts[label]
            avg_time = total_time / count if count > 0 else 0
            log_fn(
                f"{label:30s}: {count:3d} calls, "
                f"{total_time:6.2f}s total, {avg_time:6.3f}s avg"
            )

        log_fn("=" * 60 + "\n")

    def reset(self):
        """Clear all timings."""
        self.timings.clear()
        self.counts.clear()


# Global tracker instance for convenience
_global_tracker = PerformanceTracker()


def track(label: str):
    """Use global tracker as context manager."""
    return _global_tracker.track(label)


def report_performance():
    """Print global tracker report."""
    _global_tracker.report()


def reset_tracker():
    """Reset global tracker."""
    _global_tracker.reset()
