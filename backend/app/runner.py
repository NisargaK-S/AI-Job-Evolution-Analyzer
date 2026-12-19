"""Runs blocking engine calls with bounded concurrency and a deadline.

Why not asyncio.wait_for(run_in_threadpool(...)): wait_for stops WAITING but the thread keeps running, and every
timed-out request left another thread queued on the engine lock, so abandoned work piled up.

What this does instead:
  * one worker thread (the engine is serialised anyway) and at most `max_pending` jobs admitted (running + queued);
    extra requests get 503 BUSY immediately instead of queueing without limit;
  * a job that times out or whose client disconnects while still QUEUED is skipped, never started;
  * the admission slot is freed only when the thread really finishes, so a stuck call keeps counting as load;
  * abandoned runs are logged.
A call that is already running inside the engine cannot be interrupted from Python; it is allowed to finish
(it holds its slot until then). Hard-killing it would need a worker process, which is out of scope."""
import asyncio
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable

from .errors import ApiError

logger = logging.getLogger("runner")


class _Skipped(Exception):
    """Job was abandoned while it was still queued."""


class JobRunner:
    def __init__(self, timeout_s: float, max_pending: int = 2):
        self.timeout_s = timeout_s
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="engine-job")
        self._slots = threading.BoundedSemaphore(max(1, max_pending))
        self._abandoned = 0

    @property
    def abandoned(self) -> int:
        return self._abandoned

    async def run(self, fn: Callable[..., Any], *args: Any) -> Any:
        if not self._slots.acquire(blocking=False):
            raise ApiError(503, "BUSY", "The server is busy with other analyses. Please retry in a few seconds.")
        abandoned = threading.Event()

        def job() -> Any:
            if abandoned.is_set():
                raise _Skipped()
            return fn(*args)

        try:
            cf = self._executor.submit(job)
        except BaseException:
            self._slots.release()
            raise
        cf.add_done_callback(lambda _f: self._slots.release())   # also fires if cf is cancelled while queued
        try:
            return await asyncio.wait_for(asyncio.wrap_future(cf), timeout=self.timeout_s)
        except asyncio.TimeoutError:
            self._abandon(abandoned, cf, "timeout")
            raise ApiError(504, "TIMEOUT", "The analysis took too long. Please try again.")
        except asyncio.CancelledError:
            self._abandon(abandoned, cf, "client disconnected")
            raise

    def _abandon(self, flag: threading.Event, cf, reason: str) -> None:
        flag.set()
        self._abandoned += 1
        cf.cancel()                                     # succeeds only if it has not started yet
        logger.warning("Abandoned engine job (%s); %s", reason,
                       "cancelled before start" if cf.cancelled() else "already running, will finish in background")

    def shutdown(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)
