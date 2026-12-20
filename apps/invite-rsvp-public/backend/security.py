import datetime
import hashlib
import hmac
import os
import re
import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Optional

from fastapi import Request

TOKEN_PATTERN = re.compile(r"^[A-Za-z0-9_-]{12,120}$")


def is_valid_token_format(token: str) -> bool:
    return bool(token and TOKEN_PATTERN.match(token.strip()))


def hash_token(token: str) -> str:
    return hashlib.sha256(token.strip().encode("utf-8")).hexdigest()


def verify_sync_access(request: Request, auth_header: Optional[str]) -> bool:
    expected = (os.getenv("RSVP_SYNC_TOKEN") or "").strip()
    if not expected:
        return False
    prefix = "Bearer "
    if not auth_header or not auth_header.startswith(prefix):
        return False
    provided = auth_header[len(prefix) :].strip()
    if not provided:
        return False
    return hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))


def is_rsvp_open() -> bool:
    flag = (os.getenv("RSVP_OPEN") or "true").strip().lower()
    if flag in ("0", "false", "no", "off"):
        return False
    cutoff = (os.getenv("RSVP_CUTOFF_DATE") or "").strip()
    if cutoff:
        try:
            cutoff_date = datetime.date.fromisoformat(cutoff)
            if datetime.date.today() > cutoff_date:
                return False
        except ValueError:
            pass
    return True


class SlidingWindowRateLimiter:
    """Thread-safe in-memory per-IP rate limiter."""

    def __init__(self) -> None:
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, max_requests: int, window_seconds: int = 60) -> bool:
        if max_requests <= 0:
            return True
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= max_requests:
                return False
            q.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
