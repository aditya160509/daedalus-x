"""Run the 3D (VTK) and CAD (OpenCascade) kernels outside the API process.

Each kernel holds 100-300 MB for as long as its process lives. One helper process does the work,
stays warm for a burst of requests, then exits and gives all of that memory back.
"""

from __future__ import annotations

import multiprocessing
import threading
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from importlib import import_module
from typing import Any

IDLE_S = 20.0


def _run(target: str, args: tuple[Any, ...], kwargs: dict[str, Any]) -> Any:
    module, _, name = target.partition(":")
    function: Callable[..., Any] = getattr(import_module(module), name)
    return function(*args, **kwargs)


class Helper:
    """A single worker process, started on demand; calls queue rather than run side by side."""

    def __init__(self, idle_s: float = IDLE_S) -> None:
        self._idle_s = idle_s
        self._lock = threading.Lock()
        self._pool: ProcessPoolExecutor | None = None
        self._timer: threading.Timer | None = None

    @property
    def running(self) -> bool:
        return self._pool is not None

    def call(self, target: str, *args: Any, **kwargs: Any) -> Any:
        """Call "module:function" there; its result or exception comes back as if called here."""
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
            if self._pool is None:
                # spawn: forking a threaded server can deadlock the child
                self._pool = ProcessPoolExecutor(1, multiprocessing.get_context("spawn"))
            try:
                return self._pool.submit(_run, target, args, kwargs).result()
            finally:
                self._timer = timer = threading.Timer(self._idle_s, lambda: self._stop(timer))
                timer.daemon = True
                timer.start()

    def _stop(self, timer: threading.Timer) -> None:
        with self._lock:
            if self._timer is timer and self._pool is not None:
                self._pool.shutdown()
                self._pool = None


call = Helper().call
