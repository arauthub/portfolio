"""FastAPI backend for Daughter's Birthday & Naming Ceremony Invite Tracker."""

from __future__ import annotations

import asyncio
import csv
import io
import os
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from urllib.parse import quote, urlencode, urlparse

import httpx
from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .auth import (
    SESSION_COOKIE_NAME,
    SESSION_TTL_SECONDS,
    create_oauth_state,
    create_rsvp_token,
    create_session_token,
    get_google_oauth_config,
    is_auth_enabled,
    is_google_oauth_ready,
    verify_credentials,
    verify_oauth_state,
    verify_rsvp_token,
    verify_session_token,
)

from .db import (
    BASE_DIR,
    DIETARY_PREFS,
    GROUP_CATEGORIES,
    HOST_SIDES,
    INVITE_CHANNELS,
    INVITE_STATUSES,
    INVITED_WITH_OPTIONS,
    PRINTED_CARD_STATUSES,
    RSVP_STATUSES,
    get_conn,
    init_db,
    utc_now_iso,
)
from .phone import normalize_phone
from .templates import format_salutation, pick_default_scope_for_guest, render_message
from .whatsapp import build_wa_api_url, build_wa_me_url, build_wa_web_url, load_whatsapp_config, send_via_cloud_api


def _load_dotenv() -> None:
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


_load_dotenv()
init_db()

app = FastAPI(
    title="Event Invite Tracker — Birthday & Naming Ceremony",
    version="1.0.0",
)

FRONTEND_DIR = BASE_DIR / "frontend"
CARD_IMAGE_DIR = BASE_DIR / "data"
DEFAULT_ASSETS_DIR = BASE_DIR / "assets"
CARD_ALLOWED_EXTS = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}

PUBLIC_PATHS = {
    "/login",
    "/rsvp",
    "/api/auth/login",
    "/api/auth/logout",
    "/api/auth/status",
    "/api/auth/google/login",
    "/api/auth/google/callback",
    "/api/health",
    "/api/card-image",
    "/api/card-image/info",
    "/api/webhooks/whatsapp",
    "/favicon.ico",
    "/apple-touch-icon.png",
    "/site.webmanifest",
}


def _is_public_rsvp_enabled() -> bool:
    return (os.getenv("PUBLIC_RSVP_ENABLED") or "true").strip().lower() not in ("0", "false", "no", "off")


@app.middleware("http")
async def require_auth_middleware(request: Request, call_next):
    if not is_auth_enabled():
        return await call_next(request)

    path = request.url.path
    is_rsvp_route = path == "/rsvp" or path.startswith("/rsvp/") or path.startswith("/api/rsvp/")
    if (path in PUBLIC_PATHS and not is_rsvp_route) or path.startswith("/static/"):
        return await call_next(request)
    if is_rsvp_route and _is_public_rsvp_enabled():
        return await call_next(request)

    user = verify_session_token(request.cookies.get(SESSION_COOKIE_NAME))
    if user:
        request.state.auth_user = user
        return await call_next(request)

    if path.startswith("/api/"):
        return JSONResponse(status_code=401, content={"detail": "Authentication required"})
    return RedirectResponse(url="/login", status_code=302)


class LoginRequest(BaseModel):
    username: str
    passcode: str


def _find_card_image(lang: str = "mr") -> Optional[Path]:
    safe_lang = "en" if (lang or "mr").lower() == "en" else "mr"
    prefix = "invite-card-en" if safe_lang == "en" else "invite-card"
    for base_dir in (CARD_IMAGE_DIR, DEFAULT_ASSETS_DIR):
        for ext in (".jpg", ".jpeg", ".png", ".webp"):
            p = base_dir / f"{prefix}{ext}"
            if p.exists():
                return p
    return None


def _card_info_dict(lang: str) -> Dict[str, Any]:
    safe_lang = "en" if lang == "en" else "mr"
    card_path = _find_card_image(safe_lang)
    return {
        "lang": safe_lang,
        "exists": bool(card_path),
        "url": f"/api/card-image?lang={safe_lang}&v={int(card_path.stat().st_mtime)}" if card_path else "",
        "download_url": f"/api/card-image?lang={safe_lang}&download=true" if card_path else "",
        "filename": card_path.name if card_path else "",
    }


# ---------- Pydantic Models ----------


class EventUpdate(BaseModel):
    title: str = Field(..., min_length=1, max_length=150)
    honoree_name: str = Field(default="Our Little Princess", max_length=100)
    event_date: str = ""
    start_time: str = ""
    end_time: str = ""
    venue_name: str = ""
    venue_address: str = ""
    maps_url: str = ""
    e_invite_url: str = ""
    dress_code: str = ""
    notes: str = ""


class SettingsUpdate(BaseModel):
    default_country_code: str = "91"
    family_signature: str = "Our Family"
    combined_invite_preference: str = "combined"
    rsvp_meal_options: str = "Veg"
    rsvp_default_meal: str = "Veg"


class GuestPayload(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=120)
    salutation: str = ""
    mobile_raw: str = ""
    email: str = ""
    group_category: str = "Family"
    host_side: str = "Both"
    invited_with: str = "Family"
    default_adults: int = Field(default=2, ge=0, le=50)
    default_kids: int = Field(default=0, ge=0, le=50)
    dietary_pref: str = "Unknown"
    city: str = ""
    outstation: bool = False
    invite_channel: str = "WhatsApp"
    printed_card_status: str = "Not Needed"
    notes: str = ""
    invite_birthday: bool = True
    invite_naming_ceremony: bool = True
    allow_duplicate: bool = False


class InvitationPatch(BaseModel):
    is_invited: Optional[bool] = None
    invite_status: Optional[str] = None
    rsvp_status: Optional[str] = None
    confirmed_adults: Optional[int] = Field(default=None, ge=0, le=50)
    confirmed_kids: Optional[int] = Field(default=None, ge=0, le=50)
    attended: Optional[bool] = None
    blessing_or_gift_note: Optional[str] = None


class TemplatePayload(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    event_scope: str = Field(..., pattern="^(birthday|naming_ceremony|both|reminder|thank_you)$")
    body: str = Field(..., min_length=1)
    wa_template_name: str = ""
    is_default: bool = False


class PreviewRequest(BaseModel):
    guest_id: int
    scope: str = "auto"
    template_id: Optional[int] = None


class SendRequest(BaseModel):
    guest_id: int
    scope: str = "auto"
    template_id: Optional[int] = None
    provider: str = "auto"
    custom_message: Optional[str] = None
    mark_status: str = "Opened in WA"


class BulkSendRequest(BaseModel):
    guest_ids: List[int] = Field(..., min_length=1)
    scope: str = "auto"
    template_id: Optional[int] = None
    provider: str = "auto"
    mark_status: str = "Opened in WA"
    delay_ms: int = Field(default=600, ge=0, le=5000)


# ---------- Helpers ----------


def _parse_meal_options(raw: str) -> List[str]:
    seen = set()
    options: List[str] = []
    for part in (raw or "").split(","):
        cleaned = part.strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            options.append(cleaned)
    return options or ["Veg"]


def _get_settings_dict(conn: sqlite3.Connection) -> Dict[str, str]:
    rows = conn.execute("SELECT key, value FROM settings").fetchall()
    result = {row["key"]: row["value"] for row in rows}
    result.setdefault("default_country_code", "91")
    result.setdefault("family_signature", "Our Family")
    result.setdefault("combined_invite_preference", "combined")
    result.setdefault("rsvp_meal_options", "Veg")
    result.setdefault("rsvp_default_meal", "Veg")
    return result


def _get_events_map(conn: sqlite3.Connection) -> Dict[str, Dict[str, Any]]:
    rows = conn.execute("SELECT * FROM events ORDER BY id ASC").fetchall()
    return {row["slug"]: dict(row) for row in rows}


class RsvpEventSubmission(BaseModel):
    event_slug: str = Field(..., pattern="^(birthday|naming_ceremony)$")
    rsvp_status: str
    confirmed_adults: Optional[int] = Field(default=None, ge=0, le=50)
    confirmed_kids: Optional[int] = Field(default=None, ge=0, le=50)
    blessing_or_gift_note: Optional[str] = Field(default=None, max_length=500)


class RsvpSubmitRequest(BaseModel):
    dietary_pref: Optional[str] = None
    responses: List[RsvpEventSubmission] = Field(..., min_length=1)


class RsvpLookupRequest(BaseModel):
    mobile: str = Field(..., min_length=1, max_length=32)


def _resolve_public_base_url(
    events: Optional[Dict[str, Dict[str, Any]]] = None,
    request: Optional[Request] = None,
) -> str:
    env_base = os.getenv("PUBLIC_BASE_URL", "").strip().rstrip("/")
    if env_base:
        return env_base
    if events:
        for slug in ("naming_ceremony", "birthday"):
            e_url = (events.get(slug) or {}).get("e_invite_url", "").strip()
            if e_url.startswith(("http://", "https://")):
                parsed = urlparse(e_url)
                if parsed.scheme and parsed.netloc:
                    return f"{parsed.scheme}://{parsed.netloc}"
    if request is not None:
        return str(request.base_url).rstrip("/")
    return ""


def _guest_rsvp_links(
    guest_id: int,
    events: Optional[Dict[str, Dict[str, Any]]] = None,
    request: Optional[Request] = None,
) -> Dict[str, str]:
    token = create_rsvp_token(guest_id)
    rsvp_override = (os.getenv("PUBLIC_RSVP_BASE_URL") or "").strip().rstrip("/")
    base = rsvp_override or _resolve_public_base_url(events, request)
    path = f"/rsvp/{token}"
    url_base = f"{base}{path}" if base else path
    return {
        "rsvp_token": token,
        "rsvp_url_mr": f"{url_base}?lang=mr",
        "rsvp_url_en": f"{url_base}?lang=en",
    }


def _find_duplicate_guests(
    conn: sqlite3.Connection, digits: Optional[str], exclude_guest_id: Optional[int] = None
) -> List[Dict[str, Any]]:
    if not digits:
        return []
    if exclude_guest_id is not None:
        rows = conn.execute(
            "SELECT id, full_name, salutation, whatsapp_e164 FROM guests "
            "WHERE whatsapp_digits = ? AND id != ?",
            (digits, exclude_guest_id),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT id, full_name, salutation, whatsapp_e164 FROM guests WHERE whatsapp_digits = ?",
            (digits,),
        ).fetchall()
    return [dict(r) for r in rows]


def _serialize_guests(conn: sqlite3.Connection, guest_ids: Optional[List[int]] = None) -> List[Dict[str, Any]]:
    if guest_ids is not None:
        if not guest_ids:
            return []
        placeholders = ",".join("?" for _ in guest_ids)
        guest_rows = conn.execute(
            f"SELECT * FROM guests WHERE id IN ({placeholders}) ORDER BY full_name COLLATE NOCASE ASC",
            guest_ids,
        ).fetchall()
    else:
        guest_rows = conn.execute(
            "SELECT * FROM guests ORDER BY full_name COLLATE NOCASE ASC"
        ).fetchall()

    events_by_id = {
        r["id"]: r["slug"] for r in conn.execute("SELECT id, slug FROM events").fetchall()
    }
    inv_rows = conn.execute("SELECT * FROM invitations").fetchall()
    inv_by_guest: Dict[int, Dict[str, Dict[str, Any]]] = {}
    for row in inv_rows:
        slug = events_by_id.get(row["event_id"])
        if not slug:
            continue
        inv_dict = dict(row)
        inv_dict["is_invited"] = bool(inv_dict["is_invited"])
        inv_dict["attended"] = bool(inv_dict["attended"])
        inv_dict["event_slug"] = slug
        inv_by_guest.setdefault(row["guest_id"], {})[slug] = inv_dict

    # Compute duplicate counts in memory for fast warning badges
    digits_counts: Dict[str, int] = {}
    all_digits = conn.execute(
        "SELECT whatsapp_digits FROM guests WHERE whatsapp_digits IS NOT NULL AND whatsapp_digits != ''"
    ).fetchall()
    for r in all_digits:
        d = r["whatsapp_digits"]
        digits_counts[d] = digits_counts.get(d, 0) + 1

    # Recent send count
    send_counts_rows = conn.execute(
        "SELECT guest_id, COUNT(*) AS cnt, MAX(created_at) AS last_at FROM send_logs GROUP BY guest_id"
    ).fetchall()
    send_counts = {r["guest_id"]: (r["cnt"], r["last_at"]) for r in send_counts_rows}

    events_map = _get_events_map(conn)
    result = []
    for g in guest_rows:
        gd = dict(g)
        gd["salutation"] = format_salutation(gd.get("salutation"))
        gd["outstation"] = bool(gd["outstation"])
        gd["is_duplicate_phone"] = bool(
            gd["whatsapp_digits"] and digits_counts.get(gd["whatsapp_digits"], 0) > 1
        )
        invs = inv_by_guest.get(gd["id"], {})
        gd["invitations"] = invs
        cnt, last_at = send_counts.get(gd["id"], (0, None))
        gd["send_count"] = cnt
        gd["last_send_at"] = last_at
        gd.update(_guest_rsvp_links(gd["id"], events_map))
        result.append(gd)
    return result


def _is_reminder_due(inv: Optional[Dict[str, Any]], cutoff: datetime) -> bool:
    if not inv or not inv.get("is_invited"):
        return False
    if inv.get("rsvp_status") != "Pending":
        return False
    if inv.get("invite_status") not in ("Opened in WA", "Sent", "Delivered", "Read"):
        return False
    sent_at = inv.get("sent_at")
    if not sent_at:
        return False
    try:
        dt = datetime.fromisoformat(sent_at)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt <= cutoff
    except ValueError:
        return False


def _ensure_invitations(
    conn: sqlite3.Connection, guest_id: int, invite_birthday: bool, invite_naming: bool
) -> None:
    events = _get_events_map(conn)
    for slug, flag in (("birthday", invite_birthday), ("naming_ceremony", invite_naming)):
        ev = events.get(slug)
        if not ev:
            continue
        existing = conn.execute(
            "SELECT id FROM invitations WHERE guest_id = ? AND event_id = ?",
            (guest_id, ev["id"]),
        ).fetchone()
        if existing:
            conn.execute(
                "UPDATE invitations SET is_invited = ? WHERE id = ?",
                (1 if flag else 0, existing["id"]),
            )
        else:
            conn.execute(
                """
                INSERT INTO invitations (guest_id, event_id, is_invited, invite_status, rsvp_status)
                VALUES (?, ?, ?, 'Not Sent', 'Pending')
                """,
                (guest_id, ev["id"], 1 if flag else 0),
            )


def _select_template(
    conn: sqlite3.Connection, scope: str, template_id: Optional[int] = None
) -> Dict[str, Any]:
    if template_id is not None:
        row = conn.execute("SELECT * FROM message_templates WHERE id = ?", (template_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Template not found")
        return dict(row)
    row = conn.execute(
        "SELECT * FROM message_templates WHERE event_scope = ? ORDER BY is_default DESC, id ASC LIMIT 1",
        (scope,),
    ).fetchone()
    if row:
        return dict(row)
    fallback = conn.execute("SELECT * FROM message_templates ORDER BY id ASC LIMIT 1").fetchone()
    if not fallback:
        raise HTTPException(status_code=404, detail="No message templates available")
    return dict(fallback)


def _resolve_scope(guest: Dict[str, Any], requested_scope: str, preference: str) -> str:
    if requested_scope and requested_scope != "auto":
        if requested_scope not in ("birthday", "naming_ceremony", "both", "reminder", "thank_you"):
            raise HTTPException(status_code=400, detail="Invalid scope")
        return requested_scope
    invs = guest.get("invitations", {})
    b_inv = bool(invs.get("birthday", {}).get("is_invited"))
    n_inv = bool(invs.get("naming_ceremony", {}).get("is_invited"))
    return pick_default_scope_for_guest(b_inv, n_inv, preference)


def _target_event_slugs(scope: str, guest: Dict[str, Any]) -> List[str]:
    if scope == "birthday":
        return ["birthday"]
    if scope == "naming_ceremony":
        return ["naming_ceremony"]
    invs = guest.get("invitations", {})
    slugs = [s for s in ("birthday", "naming_ceremony") if invs.get(s, {}).get("is_invited")]
    return slugs or ["birthday", "naming_ceremony"]


# ---------- Endpoints: Meta & Config ----------


@app.get("/api/health")
def health() -> Dict[str, Any]:
    return {"status": "ok", "time": utc_now_iso()}


@app.get("/api/auth/status")
def auth_status(request: Request) -> Dict[str, Any]:
    enabled = is_auth_enabled()
    user = verify_session_token(request.cookies.get(SESSION_COOKIE_NAME)) if enabled else None
    return {
        "auth_enabled": enabled,
        "authenticated": bool(user) or not enabled,
        "username": user or "",
        "google_enabled": is_google_oauth_ready(),
    }


def _external_base_url(request: Request) -> str:
    override = os.getenv("PUBLIC_BASE_URL", "").strip().rstrip("/")
    if override:
        return override
    proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip() or request.url.scheme
    host = request.headers.get("x-forwarded-host", "").split(",")[0].strip() or request.headers.get("host", "") or request.url.netloc
    return f"{proto}://{host}"


@app.get("/api/auth/google/login")
def google_login(request: Request):
    if not is_google_oauth_ready():
        return RedirectResponse(url="/login?error=" + quote("Google Sign-In is not configured yet."), status_code=302)
    client_id, _, _ = get_google_oauth_config()
    state = create_oauth_state()
    redirect_uri = f"{_external_base_url(request)}/api/auth/google/callback"
    params = urlencode(
        {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "prompt": "select_account",
        }
    )
    is_https = _external_base_url(request).startswith("https://")
    resp = RedirectResponse(url=f"https://accounts.google.com/o/oauth2/v2/auth?{params}", status_code=302)
    resp.set_cookie(
        key="oauth_state",
        value=state,
        max_age=600,
        httponly=True,
        samesite="lax",
        secure=is_https,
        path="/",
    )
    return resp


@app.get("/api/auth/google/callback")
async def google_callback(
    request: Request,
    code: Optional[str] = None,
    state: Optional[str] = None,
    error: Optional[str] = None,
):
    if error:
        return RedirectResponse(url="/login?error=" + quote(f"Google sign-in cancelled ({error})."), status_code=302)
    if not is_google_oauth_ready():
        return RedirectResponse(url="/login?error=" + quote("Google Sign-In is not configured."), status_code=302)
    if not code or not verify_oauth_state(state, request.cookies.get("oauth_state")):
        return RedirectResponse(url="/login?error=" + quote("Invalid or expired Google login state. Please try again."), status_code=302)

    client_id, client_secret, allowed_emails = get_google_oauth_config()
    redirect_uri = f"{_external_base_url(request)}/api/auth/google/callback"

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            token_resp = await client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "code": code,
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "redirect_uri": redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            token_data = token_resp.json() if token_resp.content else {}
            access_token = token_data.get("access_token")
            if token_resp.status_code != 200 or not access_token:
                return RedirectResponse(url="/login?error=" + quote("Could not verify Google login token."), status_code=302)

            user_resp = await client.get(
                "https://openidconnect.googleapis.com/v1/userinfo",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            profile = user_resp.json() if user_resp.content else {}
    except httpx.HTTPError:
        return RedirectResponse(url="/login?error=" + quote("Network error contacting Google."), status_code=302)

    email = (profile.get("email") or "").strip().lower()
    if not email or not profile.get("email_verified"):
        return RedirectResponse(url="/login?error=" + quote("Google account email is not verified."), status_code=302)
    if not allowed_emails:
        return RedirectResponse(
            url="/login?error=" + quote("Set AUTH_ALLOWED_EMAILS in .env to authorize your Google account."),
            status_code=302,
        )
    if email not in allowed_emails:
        return RedirectResponse(
            url="/login?error=" + quote(f"{email} is not authorized for this family tracker."),
            status_code=302,
        )

    session_token = create_session_token(email)
    is_https = _external_base_url(request).startswith("https://")
    resp = RedirectResponse(url="/", status_code=302)
    resp.delete_cookie(key="oauth_state", path="/")
    resp.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=is_https,
        path="/",
    )
    return resp


@app.post("/api/auth/login")
def auth_login(payload: LoginRequest, request: Request):
    if not verify_credentials(payload.username, payload.passcode):
        raise HTTPException(status_code=401, detail="Invalid username or passcode")
    username = payload.username.strip()
    token = create_session_token(username)
    is_https = (
        request.headers.get("x-forwarded-proto", "").lower() == "https"
        or request.url.scheme == "https"
    )
    resp = JSONResponse({"ok": True, "username": username})
    resp.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=is_https,
        path="/",
    )
    return resp


@app.post("/api/auth/logout")
def auth_logout():
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return resp


@app.get("/api/config")
def get_config() -> Dict[str, Any]:
    wa_cfg = load_whatsapp_config()
    with get_conn() as conn:
        settings = _get_settings_dict(conn)
    mr_info = _card_info_dict("mr")
    en_info = _card_info_dict("en")
    return {
        "settings": settings,
        "whatsapp": {
            "provider": wa_cfg.provider,
            "cloud_api_ready": wa_cfg.cloud_api_ready,
            "api_version": wa_cfg.api_version,
        },
        "auth": {
            "enabled": is_auth_enabled(),
        },
        "card_image": {
            **mr_info,
            "mr": mr_info,
            "en": en_info,
        },
        "enums": {
            "group_categories": list(GROUP_CATEGORIES),
            "host_sides": list(HOST_SIDES),
            "invited_with": list(INVITED_WITH_OPTIONS),
            "dietary_prefs": list(DIETARY_PREFS),
            "invite_channels": list(INVITE_CHANNELS),
            "printed_card_statuses": list(PRINTED_CARD_STATUSES),
            "invite_statuses": list(INVITE_STATUSES),
            "rsvp_statuses": list(RSVP_STATUSES),
        },
    }


@app.get("/api/settings")
def get_settings() -> Dict[str, str]:
    with get_conn() as conn:
        return _get_settings_dict(conn)


@app.put("/api/settings")
def update_settings(payload: SettingsUpdate) -> Dict[str, str]:
    cc = "".join(ch for ch in payload.default_country_code if ch.isdigit()) or "91"
    pref = payload.combined_invite_preference if payload.combined_invite_preference in ("combined", "separate") else "combined"
    meal_options = _parse_meal_options(payload.rsvp_meal_options)
    default_meal = payload.rsvp_default_meal.strip()
    if not default_meal or default_meal not in meal_options:
        default_meal = meal_options[0]
    now = utc_now_iso()
    updates = {
        "default_country_code": cc,
        "family_signature": payload.family_signature.strip() or "Our Family",
        "combined_invite_preference": pref,
        "rsvp_meal_options": ", ".join(meal_options),
        "rsvp_default_meal": default_meal,
    }
    with get_conn() as conn:
        for k, v in updates.items():
            conn.execute(
                """
                INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (k, v, now),
            )
        return _get_settings_dict(conn)


@app.get("/api/card-image/info")
def card_image_info() -> Dict[str, Any]:
    mr_info = _card_info_dict("mr")
    en_info = _card_info_dict("en")
    return {
        **mr_info,
        "mr": mr_info,
        "en": en_info,
    }


@app.get("/api/card-image")
def get_card_image(
    lang: str = Query("mr"),
    download: bool = Query(False),
):
    safe_lang = "en" if lang.lower() == "en" else "mr"
    card_path = _find_card_image(safe_lang)
    if not card_path:
        raise HTTPException(status_code=404, detail=f"No {safe_lang} invitation card image uploaded yet")
    media_type = CARD_ALLOWED_EXTS.get(card_path.suffix.lower(), "application/octet-stream")
    headers = {}
    if download:
        dl_name = f"raut-family-invite-{'english' if safe_lang == 'en' else 'marathi'}{card_path.suffix.lower()}"
        headers["Content-Disposition"] = f'attachment; filename="{dl_name}"'
    return FileResponse(str(card_path), media_type=media_type, headers=headers)


@app.post("/api/card-image")
async def upload_card_image(
    file: UploadFile = File(...),
    lang: str = Query("mr"),
) -> Dict[str, Any]:
    safe_lang = "en" if lang.lower() == "en" else "mr"
    prefix = "invite-card-en" if safe_lang == "en" else "invite-card"
    ext = Path(file.filename or "card.jpg").suffix.lower()
    if ext not in CARD_ALLOWED_EXTS:
        raise HTTPException(status_code=400, detail="Unsupported image format (use JPG, PNG, or WebP)")
    data = await file.read()
    if not data or len(data) > 15 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image must be non-empty and under 15 MB")
    CARD_IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    for old_ext in CARD_ALLOWED_EXTS:
        old = CARD_IMAGE_DIR / f"{prefix}{old_ext}"
        if old.exists():
            old.unlink()
    target = CARD_IMAGE_DIR / f"{prefix}{ext}"
    target.write_bytes(data)
    info = _card_info_dict(safe_lang)
    return {
        "ok": True,
        **info,
    }


@app.get("/api/phone/validate")
def validate_phone_endpoint(
    raw: str = Query(""),
    exclude_guest_id: Optional[int] = Query(None),
) -> Dict[str, Any]:
    with get_conn() as conn:
        settings = _get_settings_dict(conn)
        res = normalize_phone(raw, settings["default_country_code"])
        dups = _find_duplicate_guests(conn, res.digits, exclude_guest_id) if res.valid else []
    return {
        "valid": res.valid,
        "e164": res.e164,
        "digits": res.digits,
        "display": res.display,
        "error": res.error,
        "duplicates": dups,
    }


# ---------- Endpoints: Events ----------


@app.get("/api/events")
def list_events() -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM events ORDER BY id ASC").fetchall()
        return [dict(r) for r in rows]


@app.put("/api/events/{slug}")
def update_event(slug: str, payload: EventUpdate) -> Dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT id FROM events WHERE slug = ?", (slug,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Event not found")
        now = utc_now_iso()
        conn.execute(
            """
            UPDATE events SET
                title = ?, honoree_name = ?, event_date = ?, start_time = ?, end_time = ?,
                venue_name = ?, venue_address = ?, maps_url = ?, e_invite_url = ?,
                dress_code = ?, notes = ?, updated_at = ?
            WHERE slug = ?
            """,
            (
                payload.title.strip(),
                payload.honoree_name.strip() or "Our Little Princess",
                payload.event_date.strip(),
                payload.start_time.strip(),
                payload.end_time.strip(),
                payload.venue_name.strip(),
                payload.venue_address.strip(),
                payload.maps_url.strip(),
                payload.e_invite_url.strip(),
                payload.dress_code.strip(),
                payload.notes.strip(),
                now,
                slug,
            ),
        )
        updated = conn.execute("SELECT * FROM events WHERE slug = ?", (slug,)).fetchone()
        return dict(updated)


# ---------- Endpoints: Dashboard ----------


@app.get("/api/dashboard")
def dashboard() -> Dict[str, Any]:
    _pull_public_rsvp_best_effort()
    cutoff = datetime.now(timezone.utc) - timedelta(days=3)
    with get_conn() as conn:
        events = _get_events_map(conn)
        guests = _serialize_guests(conn)
        logs_count = conn.execute("SELECT COUNT(*) FROM send_logs").fetchone()[0]

    def _empty_event_stats(slug: str) -> Dict[str, Any]:
        ev = events.get(slug, {})
        return {
            "slug": slug,
            "title": ev.get("title", slug),
            "event_date": ev.get("event_date", ""),
            "venue_name": ev.get("venue_name", ""),
            "invited_families": 0,
            "sent_families": 0,
            "not_sent_families": 0,
            "failed_families": 0,
            "rsvp_confirmed": 0,
            "rsvp_maybe": 0,
            "rsvp_declined": 0,
            "rsvp_pending": 0,
            "expected_adults": 0,
            "expected_kids": 0,
            "confirmed_adults": 0,
            "confirmed_kids": 0,
            "attended_families": 0,
            "reminders_due": 0,
        }

    per_event = {
        "birthday": _empty_event_stats("birthday"),
        "naming_ceremony": _empty_event_stats("naming_ceremony"),
    }

    total_expected_adults = 0
    total_expected_kids = 0
    duplicate_phone_guests = 0
    missing_phone_guests = 0
    printed_pending = 0
    outstation_families = 0
    dietary_counts: Dict[str, int] = {}
    side_counts: Dict[str, int] = {}
    group_counts: Dict[str, int] = {}
    invited_both = 0
    invited_birthday_only = 0
    invited_naming_only = 0

    for g in guests:
        adults = g["default_adults"]
        kids = g["default_kids"]
        total_expected_adults += adults
        total_expected_kids += kids
        if g["is_duplicate_phone"]:
            duplicate_phone_guests += 1
        if not g["whatsapp_digits"]:
            missing_phone_guests += 1
        if g["printed_card_status"] == "Pending":
            printed_pending += 1
        if g["outstation"]:
            outstation_families += 1

        diet = g["dietary_pref"] or "Unknown"
        dietary_counts[diet] = dietary_counts.get(diet, 0) + adults + kids
        side = g["host_side"] or "Both"
        side_counts[side] = side_counts.get(side, 0) + 1
        grp = g["group_category"] or "Other"
        group_counts[grp] = group_counts.get(grp, 0) + 1

        b_inv = g["invitations"].get("birthday", {})
        n_inv = g["invitations"].get("naming_ceremony", {})
        b_flag = bool(b_inv.get("is_invited"))
        n_flag = bool(n_inv.get("is_invited"))
        if b_flag and n_flag:
            invited_both += 1
        elif b_flag:
            invited_birthday_only += 1
        elif n_flag:
            invited_naming_only += 1

        for slug, inv in (("birthday", b_inv), ("naming_ceremony", n_inv)):
            if not inv or not inv.get("is_invited"):
                continue
            st = per_event[slug]
            st["invited_families"] += 1
            st["expected_adults"] += adults
            st["expected_kids"] += kids

            istatus = inv.get("invite_status", "Not Sent")
            if istatus in ("Opened in WA", "Sent", "Delivered", "Read"):
                st["sent_families"] += 1
            elif istatus == "Failed":
                st["failed_families"] += 1
            else:
                st["not_sent_families"] += 1

            rstatus = inv.get("rsvp_status", "Pending")
            if rstatus == "Confirmed":
                st["rsvp_confirmed"] += 1
                st["confirmed_adults"] += (
                    inv["confirmed_adults"] if inv.get("confirmed_adults") is not None else adults
                )
                st["confirmed_kids"] += (
                    inv["confirmed_kids"] if inv.get("confirmed_kids") is not None else kids
                )
            elif rstatus == "Maybe":
                st["rsvp_maybe"] += 1
            elif rstatus == "Declined":
                st["rsvp_declined"] += 1
            else:
                st["rsvp_pending"] += 1

            if inv.get("attended"):
                st["attended_families"] += 1
            if _is_reminder_due(inv, cutoff):
                st["reminders_due"] += 1

    any_sent = sum(
        1
        for g in guests
        if any(
            inv.get("is_invited") and inv.get("invite_status") in ("Opened in WA", "Sent", "Delivered", "Read")
            for inv in g["invitations"].values()
        )
    )
    any_pending_send = sum(
        1
        for g in guests
        if any(
            inv.get("is_invited") and inv.get("invite_status") in ("Not Sent", "Queued")
            for inv in g["invitations"].values()
        )
    )

    return {
        "total_families": len(guests),
        "total_expected_headcount": total_expected_adults + total_expected_kids,
        "total_expected_adults": total_expected_adults,
        "total_expected_kids": total_expected_kids,
        "families_sent": any_sent,
        "families_pending_send": any_pending_send,
        "invited_both": invited_both,
        "invited_birthday_only": invited_birthday_only,
        "invited_naming_only": invited_naming_only,
        "duplicate_phone_guests": duplicate_phone_guests,
        "missing_phone_guests": missing_phone_guests,
        "printed_pending": printed_pending,
        "outstation_families": outstation_families,
        "total_send_logs": logs_count,
        "events": per_event,
        "breakdowns": {
            "dietary_headcount": dietary_counts,
            "host_side_families": side_counts,
            "group_families": group_counts,
        },
    }


# ---------- Endpoints: Guests & Invitations ----------


@app.get("/api/guests")
def list_guests(
    q: str = Query(""),
    event: str = Query("all"),
    invite_status: str = Query("all"),
    rsvp_status: str = Query("all"),
    group: str = Query("all"),
    side: str = Query("all"),
    channel: str = Query("all"),
    outstation: str = Query("all"),
    needs_reminder: bool = Query(False),
    duplicates_only: bool = Query(False),
) -> List[Dict[str, Any]]:
    _pull_public_rsvp_best_effort()
    cutoff = datetime.now(timezone.utc) - timedelta(days=3)
    with get_conn() as conn:
        guests = _serialize_guests(conn)

    needle = q.strip().lower()
    filtered = []
    for g in guests:
        if needle:
            haystack = " ".join(
                [
                    g["full_name"],
                    g["salutation"],
                    g["mobile_raw"],
                    g["whatsapp_e164"] or "",
                    g["city"],
                    g["group_category"],
                    g["notes"],
                ]
            ).lower()
            if needle not in haystack:
                continue

        if group != "all" and g["group_category"] != group:
            continue
        if side != "all" and g["host_side"] != side:
            continue
        if channel != "all" and g["invite_channel"] != channel:
            continue
        if outstation == "yes" and not g["outstation"]:
            continue
        if outstation == "no" and g["outstation"]:
            continue
        if duplicates_only and not g["is_duplicate_phone"]:
            continue

        b_inv = g["invitations"].get("birthday", {})
        n_inv = g["invitations"].get("naming_ceremony", {})

        if event == "birthday":
            if not b_inv.get("is_invited"):
                continue
            target_invs = [b_inv]
        elif event == "naming_ceremony":
            if not n_inv.get("is_invited"):
                continue
            target_invs = [n_inv]
        elif event == "both":
            if not (b_inv.get("is_invited") and n_inv.get("is_invited")):
                continue
            target_invs = [b_inv, n_inv]
        else:
            target_invs = [inv for inv in (b_inv, n_inv) if inv.get("is_invited")]

        if invite_status != "all":
            if not any(inv.get("invite_status") == invite_status for inv in target_invs):
                continue

        if rsvp_status != "all":
            if not any(inv.get("rsvp_status") == rsvp_status for inv in target_invs):
                continue

        if needs_reminder:
            if not any(_is_reminder_due(inv, cutoff) for inv in target_invs):
                continue

        filtered.append(g)

    return filtered


@app.get("/api/guests/{guest_id}")
def get_guest(guest_id: int) -> Dict[str, Any]:
    with get_conn() as conn:
        items = _serialize_guests(conn, [guest_id])
        if not items:
            raise HTTPException(status_code=404, detail="Guest not found")
        guest = items[0]
        logs = conn.execute(
            "SELECT * FROM send_logs WHERE guest_id = ? ORDER BY id DESC LIMIT 30",
            (guest_id,),
        ).fetchall()
        guest["send_logs"] = [dict(r) for r in logs]
        return guest


@app.post("/api/guests", status_code=201)
def create_guest(payload: GuestPayload) -> Dict[str, Any]:
    now = utc_now_iso()
    with get_conn() as conn:
        settings = _get_settings_dict(conn)
        phone_e164: Optional[str] = None
        phone_digits: Optional[str] = None

        if payload.mobile_raw.strip():
            pr = normalize_phone(payload.mobile_raw, settings["default_country_code"])
            if not pr.valid:
                raise HTTPException(status_code=400, detail=f"Invalid mobile number: {pr.error}")
            dups = _find_duplicate_guests(conn, pr.digits)
            if dups and not payload.allow_duplicate:
                names = ", ".join(d["full_name"] for d in dups[:3])
                return JSONResponse(
                    status_code=409,
                    content={
                        "detail": f"Duplicate WhatsApp number ({pr.display}) already belongs to: {names}",
                        "code": "DUPLICATE_PHONE",
                        "duplicates": dups,
                        "normalized_phone": pr.display,
                    },
                )
            phone_e164 = pr.e164
            phone_digits = pr.digits

        cur = conn.execute(
            """
            INSERT INTO guests (
                full_name, salutation, mobile_raw, whatsapp_e164, whatsapp_digits,
                email, group_category, host_side, invited_with, default_adults, default_kids,
                dietary_pref, city, outstation, invite_channel, printed_card_status,
                notes, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.full_name.strip(),
                format_salutation(payload.salutation),
                payload.mobile_raw.strip(),
                phone_e164,
                phone_digits,
                payload.email.strip(),
                payload.group_category,
                payload.host_side,
                payload.invited_with,
                payload.default_adults,
                payload.default_kids,
                payload.dietary_pref,
                payload.city.strip(),
                1 if payload.outstation else 0,
                payload.invite_channel,
                payload.printed_card_status,
                payload.notes.strip(),
                now,
                now,
            ),
        )
        guest_id = cur.lastrowid
        _ensure_invitations(conn, guest_id, payload.invite_birthday, payload.invite_naming_ceremony)
        created = _serialize_guests(conn, [guest_id])[0]
    _sync_public_rsvp_best_effort([guest_id])
    return created


@app.put("/api/guests/{guest_id}")
def update_guest(guest_id: int, payload: GuestPayload) -> Dict[str, Any]:
    now = utc_now_iso()
    with get_conn() as conn:
        exists = conn.execute("SELECT id FROM guests WHERE id = ?", (guest_id,)).fetchone()
        if not exists:
            raise HTTPException(status_code=404, detail="Guest not found")

        settings = _get_settings_dict(conn)
        phone_e164: Optional[str] = None
        phone_digits: Optional[str] = None

        if payload.mobile_raw.strip():
            pr = normalize_phone(payload.mobile_raw, settings["default_country_code"])
            if not pr.valid:
                raise HTTPException(status_code=400, detail=f"Invalid mobile number: {pr.error}")
            dups = _find_duplicate_guests(conn, pr.digits, exclude_guest_id=guest_id)
            if dups and not payload.allow_duplicate:
                names = ", ".join(d["full_name"] for d in dups[:3])
                return JSONResponse(
                    status_code=409,
                    content={
                        "detail": f"Duplicate WhatsApp number ({pr.display}) already belongs to: {names}",
                        "code": "DUPLICATE_PHONE",
                        "duplicates": dups,
                        "normalized_phone": pr.display,
                    },
                )
            phone_e164 = pr.e164
            phone_digits = pr.digits

        conn.execute(
            """
            UPDATE guests SET
                full_name = ?, salutation = ?, mobile_raw = ?, whatsapp_e164 = ?, whatsapp_digits = ?,
                email = ?, group_category = ?, host_side = ?, invited_with = ?,
                default_adults = ?, default_kids = ?, dietary_pref = ?, city = ?, outstation = ?,
                invite_channel = ?, printed_card_status = ?, notes = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                payload.full_name.strip(),
                format_salutation(payload.salutation),
                payload.mobile_raw.strip(),
                phone_e164,
                phone_digits,
                payload.email.strip(),
                payload.group_category,
                payload.host_side,
                payload.invited_with,
                payload.default_adults,
                payload.default_kids,
                payload.dietary_pref,
                payload.city.strip(),
                1 if payload.outstation else 0,
                payload.invite_channel,
                payload.printed_card_status,
                payload.notes.strip(),
                now,
                guest_id,
            ),
        )
        _ensure_invitations(conn, guest_id, payload.invite_birthday, payload.invite_naming_ceremony)
        updated = _serialize_guests(conn, [guest_id])[0]
    _sync_public_rsvp_best_effort([guest_id])
    return updated


@app.delete("/api/guests/{guest_id}")
def delete_guest(guest_id: int) -> Dict[str, Any]:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM guests WHERE id = ?", (guest_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Guest not found")
    return {"deleted": True, "id": guest_id}


@app.patch("/api/invitations/{guest_id}/{event_slug}")
def patch_invitation(guest_id: int, event_slug: str, payload: InvitationPatch) -> Dict[str, Any]:
    now = utc_now_iso()
    with get_conn() as conn:
        ev = conn.execute("SELECT id FROM events WHERE slug = ?", (event_slug,)).fetchone()
        if not ev:
            raise HTTPException(status_code=404, detail="Event not found")
        inv = conn.execute(
            "SELECT * FROM invitations WHERE guest_id = ? AND event_id = ?",
            (guest_id, ev["id"]),
        ).fetchone()
        if not inv:
            raise HTTPException(status_code=404, detail="Invitation not found")

        fields: List[str] = []
        params: List[Any] = []

        if payload.is_invited is not None:
            fields.append("is_invited = ?")
            params.append(1 if payload.is_invited else 0)
        if payload.invite_status is not None:
            if payload.invite_status not in INVITE_STATUSES:
                raise HTTPException(status_code=400, detail="Invalid invite status")
            fields.append("invite_status = ?")
            params.append(payload.invite_status)
            if payload.invite_status in ("Opened in WA", "Sent", "Delivered", "Read") and not inv["sent_at"]:
                fields.append("sent_at = ?")
                params.append(now)
        if payload.rsvp_status is not None:
            if payload.rsvp_status not in RSVP_STATUSES:
                raise HTTPException(status_code=400, detail="Invalid RSVP status")
            fields.append("rsvp_status = ?")
            params.append(payload.rsvp_status)
            fields.append("rsvp_updated_at = ?")
            params.append(now)
        if payload.confirmed_adults is not None:
            fields.append("confirmed_adults = ?")
            params.append(payload.confirmed_adults)
        if payload.confirmed_kids is not None:
            fields.append("confirmed_kids = ?")
            params.append(payload.confirmed_kids)
        if payload.attended is not None:
            fields.append("attended = ?")
            params.append(1 if payload.attended else 0)
            fields.append("checked_in_at = ?")
            params.append(now if payload.attended else None)
        if payload.blessing_or_gift_note is not None:
            fields.append("blessing_or_gift_note = ?")
            params.append(payload.blessing_or_gift_note.strip())

        if fields:
            params.append(inv["id"])
            conn.execute(f"UPDATE invitations SET {', '.join(fields)} WHERE id = ?", params)

        updated = _serialize_guests(conn, [guest_id])[0]
    _sync_public_rsvp_best_effort([guest_id])
    return updated


# ---------- Endpoints: Templates ----------


@app.get("/api/templates")
def list_templates() -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM message_templates ORDER BY event_scope ASC, is_default DESC, id ASC"
        ).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["is_default"] = bool(d["is_default"])
            result.append(d)
        return result


@app.post("/api/templates", status_code=201)
def create_template(payload: TemplatePayload) -> Dict[str, Any]:
    now = utc_now_iso()
    with get_conn() as conn:
        if payload.is_default:
            conn.execute(
                "UPDATE message_templates SET is_default = 0 WHERE event_scope = ?",
                (payload.event_scope,),
            )
        cur = conn.execute(
            """
            INSERT INTO message_templates (name, event_scope, body, wa_template_name, is_default, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                payload.name.strip(),
                payload.event_scope,
                payload.body,
                payload.wa_template_name.strip(),
                1 if payload.is_default else 0,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM message_templates WHERE id = ?", (cur.lastrowid,)).fetchone()
        d = dict(row)
        d["is_default"] = bool(d["is_default"])
        return d


@app.put("/api/templates/{tpl_id}")
def update_template(tpl_id: int, payload: TemplatePayload) -> Dict[str, Any]:
    now = utc_now_iso()
    with get_conn() as conn:
        exists = conn.execute("SELECT id FROM message_templates WHERE id = ?", (tpl_id,)).fetchone()
        if not exists:
            raise HTTPException(status_code=404, detail="Template not found")
        if payload.is_default:
            conn.execute(
                "UPDATE message_templates SET is_default = 0 WHERE event_scope = ? AND id != ?",
                (payload.event_scope, tpl_id),
            )
        conn.execute(
            """
            UPDATE message_templates SET
                name = ?, event_scope = ?, body = ?, wa_template_name = ?, is_default = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                payload.name.strip(),
                payload.event_scope,
                payload.body,
                payload.wa_template_name.strip(),
                1 if payload.is_default else 0,
                now,
                tpl_id,
            ),
        )
        row = conn.execute("SELECT * FROM message_templates WHERE id = ?", (tpl_id,)).fetchone()
        d = dict(row)
        d["is_default"] = bool(d["is_default"])
        return d


@app.delete("/api/templates/{tpl_id}")
def delete_template(tpl_id: int) -> Dict[str, Any]:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM message_templates WHERE id = ?", (tpl_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Template not found")
    return {"deleted": True, "id": tpl_id}


# ---------- Endpoints: WhatsApp Preview, Queue, Send & Webhook ----------


@app.post("/api/whatsapp/preview")
def whatsapp_preview(req: PreviewRequest, request: Request) -> Dict[str, Any]:
    with get_conn() as conn:
        items = _serialize_guests(conn, [req.guest_id])
        if not items:
            raise HTTPException(status_code=404, detail="Guest not found")
        guest = items[0]
        settings = _get_settings_dict(conn)
        events = _get_events_map(conn)
        scope = _resolve_scope(guest, req.scope, settings["combined_invite_preference"])
        tpl = _select_template(conn, scope, req.template_id)

    rsvp_links = _guest_rsvp_links(guest["id"], events, request)
    rendered = render_message(
        tpl["body"],
        guest,
        events,
        scope,
        settings["family_signature"],
        rsvp_url=rsvp_links["rsvp_url_mr"],
    )
    digits = guest.get("whatsapp_digits") or ""
    wa_url = build_wa_me_url(digits, rendered) if digits else ""
    wa_web_url = build_wa_web_url(digits, rendered) if digits else ""
    wa_api_url = build_wa_api_url(digits, rendered) if digits else ""
    primary_media = ""
    if scope in ("birthday", "both"):
        primary_media = events.get("birthday", {}).get("e_invite_url", "")
    if not primary_media and scope in ("naming_ceremony", "both"):
        primary_media = events.get("naming_ceremony", {}).get("e_invite_url", "")

    _sync_public_rsvp_best_effort([req.guest_id])

    return {
        "guest_id": guest["id"],
        "guest_name": guest["full_name"],
        "scope": scope,
        "template_id": tpl["id"],
        "template_name": tpl["name"],
        "wa_template_name": tpl["wa_template_name"],
        "recipient_e164": guest.get("whatsapp_e164") or "",
        "valid_phone": bool(digits),
        "rendered_message": rendered,
        "wa_url": wa_url,
        "wa_web_url": wa_web_url,
        "wa_api_url": wa_api_url,
        "media_url": primary_media,
        **rsvp_links,
    }


@app.post("/api/whatsapp/send")
async def whatsapp_send(req: SendRequest, request: Request) -> Dict[str, Any]:
    wa_cfg = load_whatsapp_config()
    now = utc_now_iso()
    with get_conn() as conn:
        items = _serialize_guests(conn, [req.guest_id])
        if not items:
            raise HTTPException(status_code=404, detail="Guest not found")
        guest = items[0]
        digits = guest.get("whatsapp_digits") or ""
        if not digits:
            raise HTTPException(status_code=400, detail="Guest has no valid WhatsApp mobile number")
        settings = _get_settings_dict(conn)
        events = _get_events_map(conn)
        scope = _resolve_scope(guest, req.scope, settings["combined_invite_preference"])
        tpl = _select_template(conn, scope, req.template_id)

    rsvp_links = _guest_rsvp_links(guest["id"], events, request)
    rendered = (
        req.custom_message.strip()
        if req.custom_message and req.custom_message.strip()
        else render_message(
            tpl["body"],
            guest,
            events,
            scope,
            settings["family_signature"],
            rsvp_url=rsvp_links["rsvp_url_mr"],
        )
    )
    wa_url = build_wa_me_url(digits, rendered)
    wa_web_url = build_wa_web_url(digits, rendered)
    wa_api_url = build_wa_api_url(digits, rendered)

    provider = req.provider if req.provider in ("wa_me", "cloud_api") else wa_cfg.provider
    provider_message_id = ""
    error_detail = ""
    log_status = "opened"
    target_invite_status = req.mark_status if req.mark_status in INVITE_STATUSES else "Opened in WA"

    if provider == "cloud_api":
        media_url = ""
        if scope in ("birthday", "both"):
            media_url = events.get("birthday", {}).get("e_invite_url", "")
        if not media_url and scope in ("naming_ceremony", "both"):
            media_url = events.get("naming_ceremony", {}).get("e_invite_url", "")
        api_res = await send_via_cloud_api(
            digits=digits,
            message=rendered,
            config=wa_cfg,
            template_name=tpl.get("wa_template_name", ""),
            media_url=media_url,
        )
        log_status = api_res["status"]
        provider_message_id = api_res["provider_message_id"]
        error_detail = api_res["error_detail"]
        target_invite_status = "Sent" if api_res["ok"] else "Failed"
    else:
        log_status = "sent" if target_invite_status == "Sent" else "opened"

    target_slugs = _target_event_slugs(scope, guest)
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO send_logs (
                guest_id, event_scope, template_id, provider, recipient_e164,
                rendered_message, wa_url, status, provider_message_id, error_detail, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                guest["id"],
                scope,
                tpl["id"],
                provider,
                guest["whatsapp_e164"],
                rendered,
                wa_url,
                log_status,
                provider_message_id,
                error_detail,
                now,
            ),
        )
        log_id = cur.lastrowid

        events_by_slug = _get_events_map(conn)
        for slug in target_slugs:
            ev = events_by_slug.get(slug)
            if not ev:
                continue
            if scope == "reminder":
                conn.execute(
                    "UPDATE invitations SET reminder_sent_at = ? WHERE guest_id = ? AND event_id = ?",
                    (now, guest["id"], ev["id"]),
                )
            elif scope != "thank_you":
                conn.execute(
                    """
                    UPDATE invitations
                    SET invite_status = ?, sent_at = COALESCE(sent_at, ?)
                    WHERE guest_id = ? AND event_id = ?
                    """,
                    (target_invite_status, now, guest["id"], ev["id"]),
                )

    return {
        "ok": log_status != "failed",
        "log_id": log_id,
        "provider": provider,
        "status": log_status,
        "invite_status": target_invite_status,
        "scope": scope,
        "wa_url": wa_url,
        "wa_web_url": wa_web_url,
        "wa_api_url": wa_api_url,
        "provider_message_id": provider_message_id,
        "error_detail": error_detail,
    }


@app.post("/api/whatsapp/bulk-send")
async def whatsapp_bulk_send(req: BulkSendRequest, request: Request) -> Dict[str, Any]:
    wa_cfg = load_whatsapp_config()
    provider = req.provider if req.provider in ("wa_me", "cloud_api") else wa_cfg.provider
    target_mark = req.mark_status if req.mark_status in INVITE_STATUSES else "Opened in WA"
    unique_ids = list(dict.fromkeys(req.guest_ids))

    if provider == "cloud_api" and not wa_cfg.cloud_api_ready:
        return {
            "ok": False,
            "provider": provider,
            "cloud_api_ready": False,
            "detail": (
                "Meta WhatsApp Cloud API is not configured. Add META_WA_ACCESS_TOKEN and "
                "META_WA_PHONE_NUMBER_ID in .env for zero-click auto-sending, or use Batch Open (WhatsApp Web)."
            ),
            "summary": {"total": len(unique_ids), "ok": 0, "failed": len(unique_ids), "skipped": 0},
            "results": [],
        }

    with get_conn() as conn:
        guests_list = _serialize_guests(conn, unique_ids)
        guests_by_id = {g["id"]: g for g in guests_list}
        settings = _get_settings_dict(conn)
        events = _get_events_map(conn)
        explicit_tpl = None
        if req.template_id is not None:
            row = conn.execute("SELECT * FROM message_templates WHERE id = ?", (req.template_id,)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Template not found")
            explicit_tpl = dict(row)

    results: List[Dict[str, Any]] = []
    ok_count = 0
    failed_count = 0
    skipped_count = 0

    for idx, gid in enumerate(unique_ids):
        guest = guests_by_id.get(gid)
        if not guest:
            skipped_count += 1
            results.append({"guest_id": gid, "full_name": f"#{gid}", "ok": False, "status": "skipped", "error_detail": "Guest not found"})
            continue

        digits = guest.get("whatsapp_digits") or ""
        if not digits:
            skipped_count += 1
            results.append({
                "guest_id": gid,
                "full_name": guest["full_name"],
                "recipient_e164": "",
                "ok": False,
                "status": "skipped",
                "error_detail": "Missing valid WhatsApp mobile number",
            })
            continue

        scope = _resolve_scope(guest, req.scope, settings["combined_invite_preference"])
        if explicit_tpl:
            tpl = explicit_tpl
        else:
            with get_conn() as conn:
                tpl = _select_template(conn, scope, None)

        rsvp_links = _guest_rsvp_links(guest["id"], events, request)
        rendered = render_message(
            tpl["body"],
            guest,
            events,
            scope,
            settings["family_signature"],
            rsvp_url=rsvp_links["rsvp_url_mr"],
        )
        wa_url = build_wa_me_url(digits, rendered)
        wa_web_url = build_wa_web_url(digits, rendered)
        wa_api_url = build_wa_api_url(digits, rendered)

        provider_message_id = ""
        error_detail = ""
        now = utc_now_iso()

        if provider == "cloud_api":
            if idx > 0 and req.delay_ms > 0:
                await asyncio.sleep(req.delay_ms / 1000.0)
            media_url = ""
            if scope in ("birthday", "both"):
                media_url = events.get("birthday", {}).get("e_invite_url", "")
            if not media_url and scope in ("naming_ceremony", "both"):
                media_url = events.get("naming_ceremony", {}).get("e_invite_url", "")
            api_res = await send_via_cloud_api(
                digits=digits,
                message=rendered,
                config=wa_cfg,
                template_name=tpl.get("wa_template_name", ""),
                media_url=media_url,
            )
            log_status = api_res["status"]
            provider_message_id = api_res["provider_message_id"]
            error_detail = api_res["error_detail"]
            invite_status = "Sent" if api_res["ok"] else "Failed"
            is_ok = bool(api_res["ok"])
        else:
            log_status = "sent" if target_mark == "Sent" else "opened"
            invite_status = target_mark
            is_ok = True

        target_slugs = _target_event_slugs(scope, guest)
        with get_conn() as conn:
            conn.execute(
                """
                INSERT INTO send_logs (
                    guest_id, event_scope, template_id, provider, recipient_e164,
                    rendered_message, wa_url, status, provider_message_id, error_detail, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    guest["id"],
                    scope,
                    tpl["id"],
                    provider,
                    guest["whatsapp_e164"],
                    rendered,
                    wa_url,
                    log_status,
                    provider_message_id,
                    error_detail,
                    now,
                ),
            )
            events_by_slug = _get_events_map(conn)
            for slug in target_slugs:
                ev = events_by_slug.get(slug)
                if not ev:
                    continue
                if scope == "reminder":
                    conn.execute(
                        "UPDATE invitations SET reminder_sent_at = ? WHERE guest_id = ? AND event_id = ?",
                        (now, guest["id"], ev["id"]),
                    )
                elif scope != "thank_you":
                    conn.execute(
                        """
                        UPDATE invitations
                        SET invite_status = ?, sent_at = COALESCE(sent_at, ?)
                        WHERE guest_id = ? AND event_id = ?
                        """,
                        (invite_status, now, guest["id"], ev["id"]),
                    )

        if is_ok:
            ok_count += 1
        else:
            failed_count += 1

        results.append({
            "guest_id": gid,
            "full_name": guest["full_name"],
            "recipient_e164": guest["whatsapp_e164"],
            "scope": scope,
            "ok": is_ok,
            "status": log_status,
            "invite_status": invite_status,
            "wa_url": wa_url,
            "wa_web_url": wa_web_url,
            "wa_api_url": wa_api_url,
            "provider_message_id": provider_message_id,
            "error_detail": error_detail,
        })

    return {
        "ok": failed_count == 0,
        "provider": provider,
        "cloud_api_ready": wa_cfg.cloud_api_ready,
        "summary": {
            "total": len(unique_ids),
            "ok": ok_count,
            "failed": failed_count,
            "skipped": skipped_count,
        },
        "results": results,
    }


@app.get("/api/whatsapp/queue")
def whatsapp_queue(
    mode: str = Query("not_sent"),  # not_sent | reminders | failed | all
    event: str = Query("all"),
    group: str = Query("all"),
    side: str = Query("all"),
) -> List[Dict[str, Any]]:
    _pull_public_rsvp_best_effort()
    cutoff = datetime.now(timezone.utc) - timedelta(days=3)
    with get_conn() as conn:
        settings = _get_settings_dict(conn)
        guests = _serialize_guests(conn)

    queue: List[Dict[str, Any]] = []
    for g in guests:
        if not g.get("whatsapp_digits"):
            continue
        if group != "all" and g["group_category"] != group:
            continue
        if side != "all" and g["host_side"] != side:
            continue

        b_inv = g["invitations"].get("birthday", {})
        n_inv = g["invitations"].get("naming_ceremony", {})

        if event == "birthday":
            if not b_inv.get("is_invited"):
                continue
            relevant = [b_inv]
            recommended_scope = "birthday"
        elif event == "naming_ceremony":
            if not n_inv.get("is_invited"):
                continue
            relevant = [n_inv]
            recommended_scope = "naming_ceremony"
        else:
            relevant = [inv for inv in (b_inv, n_inv) if inv.get("is_invited")]
            if not relevant:
                continue
            recommended_scope = pick_default_scope_for_guest(
                bool(b_inv.get("is_invited")),
                bool(n_inv.get("is_invited")),
                settings["combined_invite_preference"],
            )

        if mode == "not_sent":
            if not any(inv.get("invite_status") in ("Not Sent", "Queued") for inv in relevant):
                continue
        elif mode == "reminders":
            if not any(_is_reminder_due(inv, cutoff) for inv in relevant):
                continue
            recommended_scope = "reminder"
        elif mode == "failed":
            if not any(inv.get("invite_status") == "Failed" for inv in relevant):
                continue

        g["recommended_scope"] = recommended_scope
        queue.append(g)

    return queue


@app.get("/api/send-logs")
def list_send_logs(limit: int = Query(100, ge=1, le=500)) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT l.*, g.full_name, g.salutation
            FROM send_logs l
            JOIN guests g ON g.id = l.guest_id
            ORDER BY l.id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["salutation"] = format_salutation(d.get("salutation"))
            out.append(d)
        return out


@app.get("/api/webhooks/whatsapp")
def verify_whatsapp_webhook(request: Request):
    cfg = load_whatsapp_config()
    mode = request.query_params.get("hub.mode")
    token = request.query_params.get("hub.verify_token")
    challenge = request.query_params.get("hub.challenge", "")
    if mode == "subscribe" and cfg.verify_token and token == cfg.verify_token:
        return PlainTextResponse(content=challenge, status_code=200)
    raise HTTPException(status_code=403, detail="Webhook verification failed")


@app.post("/api/webhooks/whatsapp")
async def receive_whatsapp_webhook(request: Request) -> Dict[str, Any]:
    body = await request.json()
    status_map = {"sent": "Sent", "delivered": "Delivered", "read": "Read", "failed": "Failed"}
    updated = 0
    with get_conn() as conn:
        events_map = _get_events_map(conn)
        for entry in body.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value", {})
                for st in value.get("statuses", []):
                    msg_id = st.get("id", "")
                    raw_status = (st.get("status") or "").lower()
                    if not msg_id or raw_status not in status_map:
                        continue
                    row = conn.execute(
                        "SELECT id, guest_id, event_scope FROM send_logs WHERE provider_message_id = ?",
                        (msg_id,),
                    ).fetchone()
                    if not row:
                        continue
                    conn.execute(
                        "UPDATE send_logs SET status = ? WHERE id = ?",
                        (raw_status, row["id"]),
                    )
                    mapped = status_map[raw_status]
                    slugs = (
                        ["birthday", "naming_ceremony"]
                        if row["event_scope"] == "both"
                        else [row["event_scope"]]
                    )
                    for slug in slugs:
                        ev = events_map.get(slug)
                        if ev:
                            conn.execute(
                                "UPDATE invitations SET invite_status = ? WHERE guest_id = ? AND event_id = ?",
                                (mapped, row["guest_id"], ev["id"]),
                            )
                    updated += 1
    return {"received": True, "updated": updated}


# ---------- Endpoints: CSV Import, Export & Backup ----------


def _parse_bool(val: str, default: bool = True) -> bool:
    v = (val or "").strip().lower()
    if not v:
        return default
    return v in ("1", "true", "yes", "y", "both", "invited")


def _parse_int(val: str, default: int = 0) -> int:
    try:
        return max(0, int((val or "").strip()))
    except ValueError:
        return default


@app.post("/api/import/csv")
async def import_csv(
    file: UploadFile = File(...),
    commit: bool = Query(False),
    skip_duplicates: bool = Query(True),
) -> Dict[str, Any]:
    raw_bytes = await file.read()
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw_bytes.decode("latin-1")

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise HTTPException(status_code=400, detail="CSV file is empty or missing headers")

    def _get_col(row: Dict[str, Any], *names: str) -> str:
        lower_map = {k.strip().lower(): (v or "") for k, v in row.items() if k}
        for n in names:
            if n in lower_map:
                return lower_map[n].strip()
        return ""

    now = utc_now_iso()
    results: List[Dict[str, Any]] = []
    imported = 0
    skipped = 0
    errors = 0

    with get_conn() as conn:
        settings = _get_settings_dict(conn)
        seen_digits = {
            r["whatsapp_digits"]
            for r in conn.execute(
                "SELECT whatsapp_digits FROM guests WHERE whatsapp_digits IS NOT NULL"
            ).fetchall()
        }

        for idx, row in enumerate(reader, start=2):
            name = _get_col(row, "full_name", "name", "guest_name", "guest")
            if not name:
                results.append({"row": idx, "name": "", "status": "error", "reason": "Missing name"})
                errors += 1
                continue

            mobile = _get_col(row, "mobile", "phone", "whatsapp", "mobile_raw", "number")
            phone_e164: Optional[str] = None
            phone_digits: Optional[str] = None
            warning = ""
            if mobile:
                pr = normalize_phone(mobile, settings["default_country_code"])
                if not pr.valid:
                    results.append(
                        {"row": idx, "name": name, "status": "error", "reason": f"Invalid phone: {pr.error}"}
                    )
                    errors += 1
                    continue
                phone_e164 = pr.e164
                phone_digits = pr.digits
                if phone_digits in seen_digits:
                    if skip_duplicates:
                        results.append(
                            {
                                "row": idx,
                                "name": name,
                                "phone": pr.display,
                                "status": "duplicate_skipped",
                                "reason": "Phone number already exists",
                            }
                        )
                        skipped += 1
                        continue
                    warning = "Duplicate phone number"

            inv_b = _parse_bool(_get_col(row, "invite_birthday", "birthday"), True)
            inv_n = _parse_bool(_get_col(row, "invite_naming_ceremony", "naming_ceremony", "naming"), True)
            if not inv_b and not inv_n:
                inv_b = True
                inv_n = True

            group = _get_col(row, "group_category", "group", "category") or "Family"
            if group not in GROUP_CATEGORIES:
                group = "Other"
            side = _get_col(row, "host_side", "side") or "Both"
            if side not in HOST_SIDES:
                side = "Both"
            diet = _get_col(row, "dietary_pref", "diet", "food") or "Unknown"
            if diet not in DIETARY_PREFS:
                diet = "Unknown"
            channel = _get_col(row, "invite_channel", "channel") or "WhatsApp"
            if channel not in INVITE_CHANNELS:
                channel = "WhatsApp"
            invited_with = _get_col(row, "invited_with") or "Family"
            if invited_with not in INVITED_WITH_OPTIONS:
                invited_with = "Family"
            card_status = _get_col(row, "printed_card_status") or ("Pending" if channel in ("Printed Card", "Both") else "Not Needed")
            if card_status not in PRINTED_CARD_STATUSES:
                card_status = "Not Needed"

            adults = _parse_int(_get_col(row, "adults", "default_adults"), 2)
            kids = _parse_int(_get_col(row, "kids", "children", "default_kids"), 0)

            if commit:
                cur = conn.execute(
                    """
                    INSERT INTO guests (
                        full_name, salutation, mobile_raw, whatsapp_e164, whatsapp_digits,
                        email, group_category, host_side, invited_with, default_adults, default_kids,
                        dietary_pref, city, outstation, invite_channel, printed_card_status,
                        notes, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        name,
                        format_salutation(_get_col(row, "salutation")),
                        mobile,
                        phone_e164,
                        phone_digits,
                        _get_col(row, "email"),
                        group,
                        side,
                        invited_with,
                        adults,
                        kids,
                        diet,
                        _get_col(row, "city"),
                        1 if _parse_bool(_get_col(row, "outstation"), False) else 0,
                        channel,
                        card_status,
                        _get_col(row, "notes"),
                        now,
                        now,
                    ),
                )
                _ensure_invitations(conn, cur.lastrowid, inv_b, inv_n)
                if phone_digits:
                    seen_digits.add(phone_digits)
            else:
                if phone_digits:
                    seen_digits.add(phone_digits)

            imported += 1
            results.append(
                {
                    "row": idx,
                    "name": name,
                    "phone": phone_e164 or "",
                    "events": "Both" if (inv_b and inv_n) else ("Birthday" if inv_b else "Naming"),
                    "status": "imported" if commit else "ready",
                    "reason": warning,
                }
            )

    return {
        "commit": commit,
        "summary": {"ready_or_imported": imported, "skipped": skipped, "errors": errors},
        "rows": results[:200],
    }


@app.get("/api/export/csv")
def export_csv():
    with get_conn() as conn:
        guests = _serialize_guests(conn)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "full_name",
            "salutation",
            "mobile_raw",
            "whatsapp_e164",
            "group_category",
            "host_side",
            "invited_with",
            "default_adults",
            "default_kids",
            "dietary_pref",
            "city",
            "outstation",
            "invite_channel",
            "printed_card_status",
            "invite_birthday",
            "birthday_invite_status",
            "birthday_rsvp",
            "birthday_confirmed_adults",
            "birthday_confirmed_kids",
            "birthday_attended",
            "invite_naming_ceremony",
            "naming_invite_status",
            "naming_rsvp",
            "naming_confirmed_adults",
            "naming_confirmed_kids",
            "naming_attended",
            "notes",
        ]
    )
    for g in guests:
        b = g["invitations"].get("birthday", {})
        n = g["invitations"].get("naming_ceremony", {})
        writer.writerow(
            [
                g["full_name"],
                g["salutation"],
                g["mobile_raw"],
                g["whatsapp_e164"] or "",
                g["group_category"],
                g["host_side"],
                g["invited_with"],
                g["default_adults"],
                g["default_kids"],
                g["dietary_pref"],
                g["city"],
                "yes" if g["outstation"] else "no",
                g["invite_channel"],
                g["printed_card_status"],
                "yes" if b.get("is_invited") else "no",
                b.get("invite_status", ""),
                b.get("rsvp_status", ""),
                "" if b.get("confirmed_adults") is None else b.get("confirmed_adults"),
                "" if b.get("confirmed_kids") is None else b.get("confirmed_kids"),
                "yes" if b.get("attended") else "no",
                "yes" if n.get("is_invited") else "no",
                n.get("invite_status", ""),
                n.get("rsvp_status", ""),
                "" if n.get("confirmed_adults") is None else n.get("confirmed_adults"),
                "" if n.get("confirmed_kids") is None else n.get("confirmed_kids"),
                "yes" if n.get("attended") else "no",
                g["notes"],
            ]
        )

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="invite-tracker-guests.csv"'},
    )


@app.get("/api/export/json")
def export_json() -> Dict[str, Any]:
    with get_conn() as conn:
        return {
            "exported_at": utc_now_iso(),
            "settings": _get_settings_dict(conn),
            "events": [dict(r) for r in conn.execute("SELECT * FROM events ORDER BY id").fetchall()],
            "guests": _serialize_guests(conn),
            "templates": [dict(r) for r in conn.execute("SELECT * FROM message_templates ORDER BY id").fetchall()],
            "send_logs": [dict(r) for r in conn.execute("SELECT * FROM send_logs ORDER BY id").fetchall()],
        }


# ---------- Static Frontend ----------


if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/favicon.ico")
def serve_favicon_ico():
    icon = FRONTEND_DIR / "favicon.svg"
    if icon.exists():
        return FileResponse(str(icon), media_type="image/svg+xml")
    return PlainTextResponse("", status_code=204)


@app.get("/apple-touch-icon.png")
def serve_apple_touch_icon():
    icon = FRONTEND_DIR / "apple-touch-icon.png"
    if icon.exists():
        return FileResponse(str(icon), media_type="image/png")
    raise HTTPException(status_code=404, detail="Icon not found")


@app.get("/site.webmanifest")
def serve_manifest():
    manifest = FRONTEND_DIR / "site.webmanifest"
    if manifest.exists():
        return FileResponse(str(manifest), media_type="application/manifest+json")
    raise HTTPException(status_code=404, detail="Manifest not found")


# ---------- Endpoints: Public Guest RSVP (Marathi & English) ----------


@app.post("/api/rsvp/lookup")
def public_rsvp_lookup(payload: RsvpLookupRequest, request: Request) -> Dict[str, Any]:
    with get_conn() as conn:
        settings = _get_settings_dict(conn)
        events = _get_events_map(conn)
        pr = normalize_phone(payload.mobile, settings["default_country_code"])
        if not pr.valid or not pr.digits:
            raise HTTPException(status_code=400, detail="Please enter a valid mobile number")
        rows = conn.execute(
            "SELECT id, full_name, salutation FROM guests WHERE whatsapp_digits = ? ORDER BY id ASC",
            (pr.digits,),
        ).fetchall()
    if not rows:
        raise HTTPException(status_code=404, detail="No invitation found for this mobile number")
    matches = []
    for r in rows:
        links = _guest_rsvp_links(r["id"], events, request)
        sal = format_salutation(r["salutation"])
        matches.append(
            {
                "display_name": f"{sal} {r['full_name']}".strip(),
                **links,
            }
        )
    return {"matches": matches}


@app.get("/api/rsvp/{token}")
def public_rsvp_get(token: str, lang: str = Query("mr")) -> Dict[str, Any]:
    guest_id = verify_rsvp_token(token)
    if guest_id is None:
        raise HTTPException(status_code=404, detail="Invalid or expired RSVP link")
    safe_lang = "en" if (lang or "mr").lower() == "en" else "mr"
    with get_conn() as conn:
        guest_row = conn.execute(
            "SELECT id, full_name, salutation, default_adults, default_kids, dietary_pref FROM guests WHERE id = ?",
            (guest_id,),
        ).fetchone()
        if not guest_row:
            raise HTTPException(status_code=404, detail="Invitation not found")
        settings = _get_settings_dict(conn)
        events_map = _get_events_map(conn)
        inv_rows = conn.execute(
            """
            SELECT e.slug, i.is_invited, i.rsvp_status, i.confirmed_adults, i.confirmed_kids,
                   i.blessing_or_gift_note, i.rsvp_updated_at
            FROM invitations i
            JOIN events e ON e.id = i.event_id
            WHERE i.guest_id = ? AND i.is_invited = 1
            ORDER BY e.id ASC
            """,
            (guest_id,),
        ).fetchall()

    salutation = format_salutation(guest_row["salutation"])
    display_name = f"{salutation} {guest_row['full_name']}".strip()
    invited_events = []
    for row in inv_rows:
        slug = row["slug"]
        ev = events_map.get(slug, {})
        invited_events.append(
            {
                "slug": slug,
                "title": ev.get("title", slug),
                "honoree_name": ev.get("honoree_name", ""),
                "event_date": ev.get("event_date", ""),
                "start_time": ev.get("start_time", ""),
                "end_time": ev.get("end_time", ""),
                "venue_name": ev.get("venue_name", ""),
                "venue_address": ev.get("venue_address", ""),
                "maps_url": ev.get("maps_url", ""),
                "dress_code": ev.get("dress_code", ""),
                "rsvp_status": row["rsvp_status"],
                "confirmed_adults": (
                    row["confirmed_adults"]
                    if row["confirmed_adults"] is not None
                    else guest_row["default_adults"]
                ),
                "confirmed_kids": (
                    row["confirmed_kids"]
                    if row["confirmed_kids"] is not None
                    else guest_row["default_kids"]
                ),
                "blessing_or_gift_note": row["blessing_or_gift_note"] or "",
                "rsvp_updated_at": row["rsvp_updated_at"],
            }
        )

    meal_options = _parse_meal_options(settings.get("rsvp_meal_options", "Veg"))
    default_meal = (settings.get("rsvp_default_meal") or "").strip()
    if not default_meal or default_meal not in meal_options:
        default_meal = meal_options[0]
    guest_dietary = (guest_row["dietary_pref"] or "").strip()
    effective_dietary = guest_dietary if guest_dietary in meal_options else default_meal

    return {
        "lang": safe_lang,
        "display_name": display_name,
        "family_signature": settings["family_signature"],
        "default_adults": guest_row["default_adults"],
        "default_kids": guest_row["default_kids"],
        "dietary_pref": effective_dietary,
        "default_dietary_pref": default_meal,
        "dietary_options": meal_options,
        "cards": {
            "mr": _card_info_dict("mr"),
            "en": _card_info_dict("en"),
        },
        "events": invited_events,
    }


@app.post("/api/rsvp/{token}")
def public_rsvp_submit(token: str, payload: RsvpSubmitRequest) -> Dict[str, Any]:
    guest_id = verify_rsvp_token(token)
    if guest_id is None:
        raise HTTPException(status_code=404, detail="Invalid or expired RSVP link")
    now = utc_now_iso()
    allowed_statuses = {"Confirmed", "Maybe", "Declined", "Pending"}
    with get_conn() as conn:
        guest_row = conn.execute(
            "SELECT id, default_adults, default_kids FROM guests WHERE id = ?",
            (guest_id,),
        ).fetchone()
        if not guest_row:
            raise HTTPException(status_code=404, detail="Invitation not found")

        settings = _get_settings_dict(conn)
        allowed_dietary = set(DIETARY_PREFS) | set(_parse_meal_options(settings.get("rsvp_meal_options", "Veg")))

        if payload.dietary_pref is not None:
            dietary_val = payload.dietary_pref.strip()
            if dietary_val not in allowed_dietary:
                raise HTTPException(status_code=400, detail="Invalid dietary preference")
            conn.execute(
                "UPDATE guests SET dietary_pref = ?, updated_at = ? WHERE id = ?",
                (dietary_val, now, guest_id),
            )

        updated_events = 0
        for item in payload.responses:
            if item.rsvp_status not in allowed_statuses:
                raise HTTPException(status_code=400, detail="Invalid RSVP status")
            ev = conn.execute("SELECT id FROM events WHERE slug = ?", (item.event_slug,)).fetchone()
            if not ev:
                continue
            inv = conn.execute(
                "SELECT id FROM invitations WHERE guest_id = ? AND event_id = ? AND is_invited = 1",
                (guest_id, ev["id"]),
            ).fetchone()
            if not inv:
                continue

            if item.rsvp_status == "Declined":
                adults = 0
                kids = 0
            else:
                adults = item.confirmed_adults if item.confirmed_adults is not None else guest_row["default_adults"]
                kids = item.confirmed_kids if item.confirmed_kids is not None else guest_row["default_kids"]

            note = (item.blessing_or_gift_note or "").strip() if item.blessing_or_gift_note is not None else None
            if note is not None:
                conn.execute(
                    """
                    UPDATE invitations
                    SET rsvp_status = ?, confirmed_adults = ?, confirmed_kids = ?,
                        blessing_or_gift_note = ?, rsvp_updated_at = ?
                    WHERE id = ?
                    """,
                    (item.rsvp_status, adults, kids, note, now, inv["id"]),
                )
            else:
                conn.execute(
                    """
                    UPDATE invitations
                    SET rsvp_status = ?, confirmed_adults = ?, confirmed_kids = ?,
                        rsvp_updated_at = ?
                    WHERE id = ?
                    """,
                    (item.rsvp_status, adults, kids, now, inv["id"]),
                )
            updated_events += 1

    if updated_events == 0:
        raise HTTPException(status_code=400, detail="No invited events matched your RSVP submission")

    return {"ok": True, "updated_events": updated_events, "rsvp_updated_at": now}


_LAST_RSVP_PULL_AT = 0.0


def _sync_config() -> tuple[str, Dict[str, str]]:
    url = (os.getenv("PUBLIC_RSVP_SYNC_URL") or "").strip().rstrip("/")
    token = (os.getenv("RSVP_SYNC_TOKEN") or "").strip()
    if not url:
        raise HTTPException(
            status_code=400,
            detail="PUBLIC_RSVP_SYNC_URL must be configured",
        )
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return url, headers


def _push_guests_to_public_rsvp(guest_ids: Optional[List[int]] = None) -> Dict[str, Any]:
    sync_url, headers = _sync_config()
    with get_conn() as conn:
        settings = _get_settings_dict(conn)
        events = list(_get_events_map(conn).values())
        if guest_ids:
            placeholders = ",".join("?" for _ in guest_ids)
            guests = conn.execute(
                f"SELECT id, full_name, salutation, default_adults, default_kids, dietary_pref FROM guests WHERE id IN ({placeholders}) ORDER BY id ASC",
                tuple(guest_ids),
            ).fetchall()
        else:
            guests = conn.execute(
                "SELECT id, full_name, salutation, default_adults, default_kids, dietary_pref FROM guests ORDER BY id ASC"
            ).fetchall()
        inv_rows = conn.execute(
            """
            SELECT i.guest_id, e.slug, i.rsvp_status, i.confirmed_adults, i.confirmed_kids, i.blessing_or_gift_note
            FROM invitations i
            JOIN events e ON e.id = i.event_id
            WHERE i.is_invited = 1
            """
        ).fetchall()

    invited_by_guest: Dict[int, List[str]] = {}
    rsvp_by_guest: Dict[int, Dict[str, Any]] = {}
    for r in inv_rows:
        gid = r["guest_id"]
        invited_by_guest.setdefault(gid, []).append(r["slug"])
        if r["rsvp_status"] in ("Confirmed", "Maybe", "Declined") and gid not in rsvp_by_guest:
            rsvp_by_guest[gid] = {
                "rsvp_status": r["rsvp_status"],
                "confirmed_adults": r["confirmed_adults"],
                "confirmed_kids": r["confirmed_kids"],
                "blessing_or_gift_note": r["blessing_or_gift_note"] or "",
            }

    sanitized_guests = []
    for g in guests:
        sal = format_salutation(g["salutation"])
        display_name = f"{sal} {g['full_name']}".strip()
        existing_rsvp = rsvp_by_guest.get(g["id"], {})
        sanitized_guests.append(
            {
                "token": create_rsvp_token(g["id"]),
                "guest_id": g["id"],
                "display_name": display_name,
                "default_adults": g["default_adults"],
                "default_kids": g["default_kids"],
                "invited_events": invited_by_guest.get(g["id"], ["birthday", "naming_ceremony"]),
                "dietary_pref": g["dietary_pref"],
                **existing_rsvp,
            }
        )

    payload = {
        "family_signature": settings.get("family_signature", "Raut Family"),
        "rsvp_meal_options": settings.get("rsvp_meal_options", "Veg"),
        "rsvp_default_meal": settings.get("rsvp_default_meal", "Veg"),
        "events": [
            {
                "slug": ev["slug"],
                "title": ev["title"],
                "title_mr": ev.get("title_mr", ""),
                "date_text": ev.get("date_text", ""),
                "time_text": ev.get("time_text", ""),
                "venue_name": ev.get("venue_name", ""),
                "venue_address": ev.get("venue_address", ""),
                "maps_url": ev.get("maps_url", ""),
                "dress_code": ev.get("dress_code", ""),
            }
            for ev in events
        ],
        "guests": sanitized_guests,
    }

    with httpx.Client(timeout=5.0) as client:
        res = client.post(
            f"{sync_url}/internal/sync/guests",
            headers=headers,
            json=payload,
        )
    if res.status_code >= 400:
        raise HTTPException(status_code=502, detail=f"Public RSVP sync failed: {res.text}")
    return {"ok": True, **res.json()}


def _sync_public_rsvp_best_effort(guest_ids: Optional[List[int]] = None) -> None:
    if not (os.getenv("PUBLIC_RSVP_SYNC_URL") or "").strip():
        return
    try:
        _push_guests_to_public_rsvp(guest_ids)
    except Exception:
        pass


def _pull_responses_from_public_rsvp() -> Dict[str, Any]:
    sync_url, headers = _sync_config()
    with httpx.Client(timeout=5.0) as client:
        res = client.get(
            f"{sync_url}/internal/sync/responses",
            params={"only_unsynced": "true"},
            headers=headers,
        )
    if res.status_code >= 400:
        raise HTTPException(status_code=502, detail=f"Public RSVP pull failed: {res.text}")

    responses = res.json().get("responses", [])
    applied_guests = 0
    acked_hashes: List[str] = []
    now = utc_now_iso()

    with get_conn() as conn:
        for item in responses:
            gid = item.get("guest_id")
            status = item.get("rsvp_status")
            if not gid or status not in ("Confirmed", "Maybe", "Declined"):
                continue
            adults = 0 if status == "Declined" else int(item.get("confirmed_adults") or 0)
            kids = 0 if status == "Declined" else int(item.get("confirmed_kids") or 0)
            dietary = (item.get("dietary_pref") or "Veg").strip()
            note = (item.get("blessing_or_gift_note") or "").strip()
            submitted_at = item.get("submitted_at") or now

            conn.execute(
                "UPDATE guests SET dietary_pref = ?, updated_at = ? WHERE id = ?",
                (dietary, now, gid),
            )
            conn.execute(
                """
                UPDATE invitations
                SET rsvp_status = ?, confirmed_adults = ?, confirmed_kids = ?,
                    blessing_or_gift_note = ?, rsvp_updated_at = ?
                WHERE guest_id = ? AND is_invited = 1
                """,
                (status, adults, kids, note, submitted_at, gid),
            )
            applied_guests += 1
            if item.get("token_hash"):
                acked_hashes.append(item["token_hash"])

    if acked_hashes:
        with httpx.Client(timeout=5.0) as client:
            client.post(
                f"{sync_url}/internal/sync/ack",
                headers=headers,
                json={"token_hashes": acked_hashes},
            )

    return {"ok": True, "applied_guests": applied_guests, "acked": len(acked_hashes)}


def _pull_public_rsvp_best_effort() -> None:
    global _LAST_RSVP_PULL_AT
    if not (os.getenv("PUBLIC_RSVP_SYNC_URL") or "").strip():
        return
    now_ts = time.monotonic()
    if now_ts - _LAST_RSVP_PULL_AT < 10.0:
        return
    _LAST_RSVP_PULL_AT = now_ts
    try:
        _pull_responses_from_public_rsvp()
    except Exception:
        pass


@app.post("/api/rsvp-sync/push-guests")
def push_guests_to_public_rsvp() -> Dict[str, Any]:
    return _push_guests_to_public_rsvp()


@app.post("/api/rsvp-sync/pull")
def pull_responses_from_public_rsvp() -> Dict[str, Any]:
    return _pull_responses_from_public_rsvp()


@app.get("/rsvp")
@app.get("/rsvp/{token}")
def serve_rsvp_page(token: Optional[str] = None):
    rsvp_file = FRONTEND_DIR / "rsvp.html"
    if not rsvp_file.exists():
        return PlainTextResponse("RSVP page not found", status_code=404)
    return FileResponse(str(rsvp_file), headers={"Cache-Control": "no-cache"})


@app.get("/login")
def serve_login(request: Request):
    if not is_auth_enabled() or verify_session_token(request.cookies.get(SESSION_COOKIE_NAME)):
        return RedirectResponse(url="/", status_code=302)
    login_file = FRONTEND_DIR / "login.html"
    if not login_file.exists():
        return PlainTextResponse("Login page not found", status_code=404)
    return FileResponse(str(login_file), headers={"Cache-Control": "no-cache"})


@app.get("/")
def serve_index():
    index_file = FRONTEND_DIR / "index.html"
    if not index_file.exists():
        return PlainTextResponse("Frontend not found", status_code=404)
    return FileResponse(str(index_file), headers={"Cache-Control": "no-cache"})
