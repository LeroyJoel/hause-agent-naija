import threading
import time


class TokenBucketRateLimiter:
    """A simple thread-safe token-bucket rate limiter.

    rate: tokens per second
    capacity: maximum tokens in the bucket
    """

    def __init__(self, rate: float = 1.0, capacity: int = 5):
        self.rate = float(rate)
        self.capacity = int(capacity)
        self._tokens = float(capacity)
        self._last = time.monotonic()
        self._lock = threading.Lock()

    def _add_tokens(self):
        now = time.monotonic()
        elapsed = now - self._last
        if elapsed <= 0:
            return
        self._tokens = min(self.capacity, self._tokens + elapsed * self.rate)
        self._last = now

    def consume(self, tokens: float = 1.0, block: bool = True, timeout: float = 10.0):
        """Consume tokens. If block=True, wait until tokens available or timeout."""
        deadline = time.monotonic() + timeout
        while True:
            with self._lock:
                self._add_tokens()
                if self._tokens >= tokens:
                    self._tokens -= tokens
                    return True
            if not block:
                return False
            if time.monotonic() > deadline:
                raise TimeoutError("Rate limiter: timeout waiting for tokens")
            time.sleep(0.05)
