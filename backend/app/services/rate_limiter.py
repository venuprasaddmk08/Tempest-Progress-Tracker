"""
app/services/rate_limiter.py
────────────────────────────
In-memory progressive rate limiter for sensitive endpoints:
- Login attempts
- Registration
- OTP dispatch
- OTP verification
"""
from __future__ import annotations

import time
from collections import defaultdict
from typing import Dict, List, Tuple


class InMemoryRateLimiter:
    """Sliding-window in-memory rate limiter per key (e.g., client IP or action:target)."""

    def __init__(self) -> None:
        # key -> list of timestamp floats
        self._events: Dict[str, List[float]] = defaultdict(list)

    def is_allowed(self, key: str, max_attempts: int, window_seconds: int) -> Tuple[bool, int]:
        """
        Check if key has exceeded max_attempts within window_seconds.
        Returns (is_allowed: bool, retry_after_seconds: int).
        """
        now = time.time()
        window_start = now - window_seconds
        
        # Clean expired events
        self._events[key] = [t for t in self._events[key] if t > window_start]
        
        if len(self._events[key]) >= max_attempts:
            oldest = self._events[key][0]
            retry_after = max(1, int(oldest + window_seconds - now))
            return False, retry_after

        self._events[key].append(now)
        return True, 0

    def reset(self, key: str) -> None:
        """Reset rate-limit history for a key."""
        if key in self._events:
            del self._events[key]


# Global rate-limiter instance
limiter = InMemoryRateLimiter()

