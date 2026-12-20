import datetime
import hashlib
import hmac
import os
import secrets
import threading
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Deque, Dict, Optional

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


def get_signing_secret() -> bytes:
    env_secret = (os.getenv("RSVP_SIGNING_SECRET") or os.getenv("AUTH_SECRET") or "").strip()
    if env_secret:
        return env_secret.encode("utf-8")
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    secret_file = DATA_DIR / ".rsvp_signing_secret"
    if secret_file.exists():
        saved = secret_file.read_text(encoding="utf-8").strip()
        if saved:
            return saved.encode("utf-8")
    generated = secrets.token_hex(32)
    secret_file.write_text(generated, encoding="utf-8")
    return generated.encode("utf-8")


def sign_rsvp_token(guest_id: int) -> str:
    msg = f"rsvp:{guest_id}".encode("ascii")
    sig = hmac.new(get_signing_secret(), msg, hashlib.sha256).hexdigest()[:24]
    return f"{guest_id}-{sig}"


def verify_rsvp_token(token: str) -> Optional[int]:
    if not token or "-" not in token:
        return None
    parts = token.strip().split("-", 1)
    if len(parts) != 2 or not parts[0].isdigit():
        return None
    guest_id = int(parts[0])
    msg = f"rsvp:{guest_id}".encode("ascii")
    expected = hmac.new(get_signing_secret(), msg, hashlib.sha256).hexdigest()[:24]
    if not hmac.compare_digest(parts[1], expected):
        return None
    return guest_id


def hash_token(token: str) -> str:
    return hmac.new(get_signing_secret(), token.strip().encode("utf-8"), hashlib.sha256).hexdigest()


def verify_sync_bearer(auth_header: Optional[str]) -> bool:
    expected = (os.getenv("RSVP_SYNC_TOKEN") or "").strip()
    if not expected or not auth_header:
        return False
    prefix = "Bearer "
    if not auth_header.startswith(prefix):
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
