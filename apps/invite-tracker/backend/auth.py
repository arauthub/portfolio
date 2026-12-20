"""Lightweight HMAC-signed session cookie authentication for Invite Tracker."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from pathlib import Path
from typing import Optional

from .db import BASE_DIR

SESSION_COOKIE_NAME = "invite_session"
SESSION_TTL_SECONDS = 60 * 60 * 24 * 14  # 14 days


def is_auth_enabled() -> bool:
    val = os.getenv("AUTH_ENABLED", "true").strip().lower()
    return val not in ("0", "false", "no", "off")


def get_auth_credentials() -> tuple[str, str]:
    username = os.getenv("AUTH_USERNAME", "admin").strip() or "admin"
    passcode = os.getenv("AUTH_PASSCODE", "raut2026").strip() or "raut2026"
    return username, passcode


def get_google_oauth_config() -> tuple[str, str, set[str]]:
    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
    raw_emails = os.getenv("AUTH_ALLOWED_EMAILS", "")
    allowed = {e.strip().lower() for e in raw_emails.split(",") if e.strip()}
    return client_id, client_secret, allowed


def is_google_oauth_ready() -> bool:
    cid, csec, _ = get_google_oauth_config()
    return bool(cid and csec)


def create_oauth_state() -> str:
    nonce = secrets.token_urlsafe(24)
    sig = hmac.new(_get_signing_secret(), nonce.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{nonce}.{sig}"


def verify_oauth_state(state: Optional[str], cookie_state: Optional[str]) -> bool:
    if not state or not cookie_state or "." not in state:
        return False
    if not hmac.compare_digest(state, cookie_state):
        return False
    nonce, sig = state.rsplit(".", 1)
    expected = hmac.new(_get_signing_secret(), nonce.encode("ascii"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig, expected)


def _get_signing_secret() -> bytes:
    env_secret = os.getenv("AUTH_SECRET", "").strip()
    if env_secret:
        return env_secret.encode("utf-8")

    secret_file = Path(os.getenv("INVITE_DB_PATH", str(BASE_DIR / "data" / "invites.db"))).parent / ".session_secret"
    try:
        secret_file.parent.mkdir(parents=True, exist_ok=True)
        if secret_file.exists():
            raw = secret_file.read_text(encoding="utf-8").strip()
            if raw:
                return raw.encode("utf-8")
        generated = secrets.token_hex(32)
        secret_file.write_text(generated, encoding="utf-8")
        return generated.encode("utf-8")
    except OSError:
        # Fallback ephemeral secret if data dir is read-only
        return secrets.token_bytes(32)


def verify_credentials(username: str, passcode: str) -> bool:
    expected_user, expected_pass = get_auth_credentials()
    user_ok = hmac.compare_digest((username or "").strip().encode("utf-8"), expected_user.encode("utf-8"))
    pass_ok = hmac.compare_digest((passcode or "").strip().encode("utf-8"), expected_pass.encode("utf-8"))
    return user_ok and pass_ok


def create_session_token(username: str) -> str:
    payload = {"u": username, "exp": int(time.time()) + SESSION_TTL_SECONDS}
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(_get_signing_secret(), b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def verify_session_token(token: Optional[str]) -> Optional[str]:
    if not token or "." not in token:
        return None
    b64, sig = token.rsplit(".", 1)
    expected_sig = hmac.new(_get_signing_secret(), b64.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        return None
    try:
        padded = b64 + "=" * (-len(b64) % 4)
        data = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
        if int(data.get("exp", 0)) < int(time.time()):
            return None
        return str(data.get("u") or "")
    except Exception:
        return None


def create_rsvp_token(guest_id: int) -> str:
    """Create a deterministic HMAC-signed RSVP token for a guest (no DB migration needed)."""
    msg = f"rsvp:{guest_id}".encode("ascii")
    sig = hmac.new(_get_signing_secret(), msg, hashlib.sha256).hexdigest()[:24]
    return f"{guest_id}-{sig}"


def verify_rsvp_token(token: Optional[str]) -> Optional[int]:
    """Verify a signed RSVP token and return its guest_id, or None if invalid."""
    if not token or "-" not in token:
        return None
    raw_id, sig = token.rsplit("-", 1)
    if not raw_id.isdigit() or not sig:
        return None
    guest_id = int(raw_id)
    msg = f"rsvp:{guest_id}".encode("ascii")
    expected = hmac.new(_get_signing_secret(), msg, hashlib.sha256).hexdigest()[:24]
    if not hmac.compare_digest(sig, expected):
        return None
    return guest_id
