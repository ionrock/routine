"""
Core routine implementation
"""
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Any


# Global thread pool
_thread_pool = None
_pool_lock = threading.Lock()


def _get_thread_pool() -> ThreadPoolExecutor:
    """Get or create the global thread pool"""
    global _thread_pool
    if _thread_pool is None:
        with _pool_lock:
            if _thread_pool is None:
                _thread_pool = ThreadPoolExecutor(max_workers=os.cpu_count())
    return _thread_pool


class Routine:
    """Represents a running routine (similar to Go's goroutine)"""
    
    def __init__(self, future):
        self._future = future
    
    def result(self, timeout=None):
        """Get the result of the routine (blocks until complete)"""
        return self._future.result(timeout=timeout)


def routine(func: Callable, *args, **kwargs) -> Routine:
    """
    Spawn a new routine (similar to Go's 'go' keyword)
    
    Args:
        func: The callable to execute in a separate thread
        *args: Positional arguments to pass to func
        **kwargs: Keyword arguments to pass to func
    
    Returns:
        A Routine object representing the running routine
    """
    pool = _get_thread_pool()
    future = pool.submit(func, *args, **kwargs)
    return Routine(future)
