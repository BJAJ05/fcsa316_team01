"""In-memory rolling quotas for one worker and one replica."""

from collections import deque
from math import ceil
from time import monotonic


class RateLimiter:
    def __init__(self, settings):
        self.windows = (
            (60, settings.requests_per_minute, deque()),
            (86400, settings.requests_per_day, deque()),
        )
        self.max_concurrent = settings.max_concurrent
        self.in_flight = 0

    def try_acquire(self):
        """Reserve a provider call or return its Retry-After in seconds.

        These state updates never yield to another task on the worker's event loop.
        """
        now = monotonic()
        retry_after = 0
        for duration, limit, calls in self.windows:
            while calls and now - calls[0] >= duration:
                calls.popleft()
            if len(calls) >= limit:
                retry_after = max(retry_after, ceil(calls[0] + duration - now))
        if retry_after:
            return retry_after
        if self.in_flight >= self.max_concurrent:
            return 2
        for _, _, calls in self.windows:
            calls.append(now)
        self.in_flight += 1
        return None

    def release(self):
        self.in_flight -= 1
