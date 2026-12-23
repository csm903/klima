"""Run blocking calls without holding up the interface or the exit."""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Callable


async def in_thread[T](job: Callable[[], T]) -> T:
    """Await `job` on a daemon thread.

    Unlike `asyncio.to_thread`, a slow request never delays quitting: executor
    threads are joined at exit, daemon threads are not.
    """
    loop = asyncio.get_running_loop()
    future: asyncio.Future[T] = loop.create_future()

    def deliver(result: T | None, error: Exception | None) -> None:
        if future.done():
            return  # cancelled while the job was running
        if error is not None:
            future.set_exception(error)
        else:
            future.set_result(result)  # type: ignore[arg-type]

    def run() -> None:
        result, error = None, None
        try:
            result = job()
        except Exception as caught:
            error = caught
        try:
            loop.call_soon_threadsafe(deliver, result, error)
        except RuntimeError:
            pass  # the app has already exited

    threading.Thread(target=run, daemon=True, name="klima-fetch").start()
    return await future
