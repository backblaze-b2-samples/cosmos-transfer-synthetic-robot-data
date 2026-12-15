"""In-process FIFO with one worker thread: one GPU job at a time.

This is deliberately not a scheduler. Jobs live in memory, so a restart drops
the queue; `service.runs` marks any run left in an active status by a previous
process as failed ("interrupted") the next time it is read.
"""

import logging
import queue
import threading
from collections.abc import Callable

logger = logging.getLogger(__name__)

_queue: "queue.Queue[tuple[str, Callable[[], None]]]" = queue.Queue()
_active: set[str] = set()
_lock = threading.Lock()
_worker: threading.Thread | None = None
_inline = False


def set_inline(value: bool) -> None:
    """Run jobs synchronously inside `submit` (tests and the CLI)."""
    global _inline
    _inline = value


def is_active(run_id: str) -> bool:
    with _lock:
        return run_id in _active


def _work() -> None:
    while True:
        run_id, fn = _queue.get()
        try:
            fn()
        except Exception:  # the job records its own failure; never kill the worker
            logger.exception("job %s raised", run_id)
        finally:
            with _lock:
                _active.discard(run_id)
            _queue.task_done()


def submit(run_id: str, fn: Callable[[], None]) -> None:
    global _worker
    with _lock:
        _active.add(run_id)
    if _inline:
        try:
            fn()
        finally:
            with _lock:
                _active.discard(run_id)
        return
    with _lock:
        if _worker is None or not _worker.is_alive():
            _worker = threading.Thread(target=_work, name="generation-worker", daemon=True)
            _worker.start()
    _queue.put((run_id, fn))


def queued_count() -> int:
    return _queue.qsize()
