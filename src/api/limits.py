"""
A small per-client request limiter.

A public demo spends the owner's Gemini quota, so each client address gets a
fixed number of plans per hour. It lives in process memory, which is enough to
stop one visitor from using up the quota, but it is not shared between
serverless instances, so treat it as a brake and not as a guarantee.
"""

import threading
import time
from collections import defaultdict, deque

WINDOW_SECONDS = 3600

_lock = threading.Lock()
_hits: dict[str, deque] = defaultdict(deque)


def check(client: str, limit: int, now: float | None = None) -> int:
    """
    Record one request. Returns 0 when allowed, otherwise the number of
    seconds until the client may try again.
    """

    if limit <= 0:
        return 0

    now = time.time() if now is None else now

    with _lock:
        hits = _hits[client]

        while hits and hits[0] <= now - WINDOW_SECONDS:
            hits.popleft()

        if len(hits) >= limit:
            return int(hits[0] + WINDOW_SECONDS - now) + 1

        hits.append(now)

        # Forget clients that have gone quiet, so the table cannot grow forever.
        if len(_hits) > 5000:
            for key in [k for k, v in _hits.items() if not v or v[-1] <= now - WINDOW_SECONDS]:
                del _hits[key]

        return 0


def reset() -> None:
    with _lock:
        _hits.clear()
