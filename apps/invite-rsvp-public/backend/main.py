import datetime
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .db import DEFAULT_EVENTS, get_conn, init_db
from .security import (
    SlidingWindowRateLimiter,
    hash_token,
    is_rsvp_open,
    is_valid_token_format,
    verify_sync_access,
)

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
ASSETS_DIR = BASE_DIR / "assets"

ALLOWED_RSVP_STATUSES = ("Confirmed", "Maybe", "Declined")
rate_limiter = SlidingWindowRateLimiter()


def utc_now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _parse_meal_options(raw: str) -> List[str]:
    seen = set()
    options: List[str] = []
    for part in (raw or "").split(","):
        cleaned = part.strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            options.append(cleaned)
    return options or ["Veg"]


def _client_ip(request: Request) -> str:
    xff = (request.headers.get("x-forwarded-for") or "").strip()
    if xff:
        return xff.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _get_config(conn) -> Dict[str, str]:
    rows = conn.execute("SELECT key, value FROM public_config").fetchall()
    cfg = {r["key"]: r["value"] for r in rows}
    cfg.setdefault("family_signature", "Raut Family")
    cfg.setdefault("rsvp_meal_options", "Veg")
    cfg.setdefault("rsvp_default_meal", "Veg")
    cfg.setdefault("events_json", json.dumps(DEFAULT_EVENTS, ensure_ascii=False))
    return cfg


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Raut Family RSVP Collector (Public)",
    version="1.0.0",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    if request.url.path.startswith("/api/rsvp/") or request.url.path.startswith("/internal/"):
        response.headers["Cache-Control"] = "no-store"
    return response


class UnifiedRsvpSubmitRequest(BaseModel):
    rsvp_status: str
    confirmed_adults: Optional[int] = Field(default=None, ge=0, le=50)
    confirmed_kids: Optional[int] = Field(default=None, ge=0, le=50)
    dietary_pref: Optional[str] = Field(default=None, max_length=60)
    blessing_or_gift_note: Optional[str] = Field(default=None, max_length=500)
    website: Optional[str] = Field(default="", max_length=120)


class SyncGuestItem(BaseModel):
    token: str = Field(..., min_length=5, max_length=120)
    guest_id: int = Field(..., ge=1)
    display_name: str = Field(..., min_length=1, max_length=160)
    default_adults: int = Field(default=2, ge=0, le=50)
    default_kids: int = Field(default=0, ge=0, le=50)
    invited_events: List[str] = Field(default_factory=lambda: ["birthday", "naming_ceremony"])
    rsvp_status: Optional[str] = None
    confirmed_adults: Optional[int] = Field(default=None, ge=0, le=50)
    confirmed_kids: Optional[int] = Field(default=None, ge=0, le=50)
    dietary_pref: Optional[str] = None
    blessing_or_gift_note: Optional[str] = None


class SyncEventMeta(BaseModel):
    slug: str
    title: str
    title_mr: str = ""
    date_text: str = ""
    time_text: str = ""
    venue_name: str = ""
    venue_address: str = ""
    maps_url: str = ""
    dress_code: str = ""


class SyncGuestsPayload(BaseModel):
    family_signature: str = "Raut Family"
    rsvp_meal_options: str = "Veg"
    rsvp_default_meal: str = "Veg"
    events: Optional[List[SyncEventMeta]] = None
    guests: List[SyncGuestItem] = Field(default_factory=list)


class SyncAckPayload(BaseModel):
    token_hashes: List[str] = Field(default_factory=list)


@app.get("/healthz")
def healthz() -> Dict[str, Any]:
    return {"status": "ok", "rsvp_open": is_rsvp_open()}


@app.get("/apple-touch-icon.png")
def apple_touch_icon():
    path = FRONTEND_DIR / "apple-touch-icon.png"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(str(path), media_type="image/png")


@app.get("/api/card-image")
def get_card_image(lang: str = Query("mr")):
    safe_lang = "en" if (lang or "mr").lower() == "en" else "mr"
    filename = "invite-card-en.jpg" if safe_lang == "en" else "invite-card.jpg"
    path = ASSETS_DIR / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="Card image not found")
    return FileResponse(str(path), media_type="image/jpeg")


@app.get("/rsvp/{token}")
def rsvp_page(token: str):
    if not is_valid_token_format(token):
        raise HTTPException(status_code=404, detail="Invitation not found")
    return FileResponse(
        str(FRONTEND_DIR / "rsvp.html"),
        media_type="text/html",
        headers={"Cache-Control": "no-store"},
    )


@app.get("/api/rsvp/{token}")
def public_rsvp_get(token: str, request: Request, lang: str = Query("mr")) -> Dict[str, Any]:
    limit = int(os.getenv("RATE_LIMIT_GET_PER_MIN", "30"))
    if not rate_limiter.allow(f"get:{_client_ip(request)}", max_requests=limit):
        raise HTTPException(status_code=429, detail="Too many requests. Please wait a moment.")

    if not is_valid_token_format(token):
        raise HTTPException(status_code=404, detail="Invitation not found")

    t_hash = hash_token(token)
    safe_lang = "en" if (lang or "mr").lower() == "en" else "mr"

    with get_conn() as conn:
        guest = conn.execute(
            "SELECT * FROM public_guests WHERE token_hash = ?",
            (t_hash,),
        ).fetchone()
        if not guest:
            raise HTTPException(status_code=404, detail="Invitation not found")

        cfg = _get_config(conn)
        existing = conn.execute(
            "SELECT * FROM public_rsvp_responses WHERE token_hash = ?",
            (t_hash,),
        ).fetchone()

    meal_options = _parse_meal_options(cfg.get("rsvp_meal_options", "Veg"))
    default_meal = (cfg.get("rsvp_default_meal") or "").strip()
    if not default_meal or default_meal not in meal_options:
        default_meal = meal_options[0]

    invited_slugs = json.loads(guest["invited_events_json"] or '["birthday","naming_ceremony"]')
    all_events = json.loads(cfg.get("events_json") or "[]") or DEFAULT_EVENTS
    invited_events = [ev for ev in all_events if ev.get("slug") in invited_slugs]
    if not invited_events:
        invited_events = all_events

    if existing:
        stored_diet = (existing["dietary_pref"] or "").strip()
        effective_diet = stored_diet if stored_diet in meal_options else default_meal
        response_data = {
            "rsvp_status": existing["rsvp_status"],
            "confirmed_adults": existing["confirmed_adults"],
            "confirmed_kids": existing["confirmed_kids"],
            "dietary_pref": effective_diet,
            "blessing_or_gift_note": existing["blessing_or_gift_note"],
            "submitted_at": existing["submitted_at"],
        }
    else:
        effective_diet = default_meal
        response_data = {
            "rsvp_status": "Pending",
            "confirmed_adults": guest["default_adults"],
            "confirmed_kids": guest["default_kids"],
            "dietary_pref": effective_diet,
            "blessing_or_gift_note": "",
            "submitted_at": None,
        }

    return {
        "lang": safe_lang,
        "rsvp_open": is_rsvp_open(),
        "display_name": guest["display_name"],
        "family_signature": cfg["family_signature"],
        "default_adults": guest["default_adults"],
        "default_kids": guest["default_kids"],
        "dietary_pref": effective_diet,
        "default_dietary_pref": default_meal,
        "dietary_options": meal_options,
        "events": invited_events,
        "response": response_data,
        "cards": {
            "mr": {"url": "/api/card-image?lang=mr"},
            "en": {"url": "/api/card-image?lang=en"},
        },
    }


@app.post("/api/rsvp/{token}")
def public_rsvp_submit(token: str, payload: UnifiedRsvpSubmitRequest, request: Request) -> Dict[str, Any]:
    if not is_rsvp_open():
        raise HTTPException(status_code=403, detail="RSVP submissions are currently closed")

    limit = int(os.getenv("RATE_LIMIT_POST_PER_MIN", "8"))
    if not rate_limiter.allow(f"post:{_client_ip(request)}", max_requests=limit):
        raise HTTPException(status_code=429, detail="Too many submissions. Please wait a minute.")

    if (payload.website or "").strip():
        raise HTTPException(status_code=400, detail="Invalid submission")

    if not is_valid_token_format(token):
        raise HTTPException(status_code=404, detail="Invitation not found")

    if payload.rsvp_status not in ALLOWED_RSVP_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid RSVP status")

    t_hash = hash_token(token)
    now = utc_now_iso()

    with get_conn() as conn:
        guest = conn.execute(
            "SELECT * FROM public_guests WHERE token_hash = ?",
            (t_hash,),
        ).fetchone()
        if not guest:
            raise HTTPException(status_code=404, detail="Invitation not found")
        guest_id = guest["guest_id"]

        cfg = _get_config(conn)
        meal_options = _parse_meal_options(cfg.get("rsvp_meal_options", "Veg"))
        default_meal = (cfg.get("rsvp_default_meal") or "").strip()
        if not default_meal or default_meal not in meal_options:
            default_meal = meal_options[0]

        dietary_val = (payload.dietary_pref or default_meal).strip()
        if dietary_val not in meal_options:
            raise HTTPException(status_code=400, detail="Invalid dietary preference")

        if payload.rsvp_status == "Declined":
            adults = 0
            kids = 0
        else:
            adults = payload.confirmed_adults if payload.confirmed_adults is not None else guest["default_adults"]
            kids = payload.confirmed_kids if payload.confirmed_kids is not None else guest["default_kids"]

        note = (payload.blessing_or_gift_note or "").strip()

        conn.execute(
            """
            INSERT INTO public_rsvp_responses (
                token_hash, guest_id, rsvp_status, confirmed_adults, confirmed_kids,
                dietary_pref, blessing_or_gift_note, submitted_at, synced_to_admin
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)
            ON CONFLICT(token_hash) DO UPDATE SET
                rsvp_status = excluded.rsvp_status,
                confirmed_adults = excluded.confirmed_adults,
                confirmed_kids = excluded.confirmed_kids,
                dietary_pref = excluded.dietary_pref,
                blessing_or_gift_note = excluded.blessing_or_gift_note,
                submitted_at = excluded.submitted_at,
                synced_to_admin = 0
            """,
            (t_hash, guest_id, payload.rsvp_status, adults, kids, dietary_val, note, now),
        )

    return {
        "ok": True,
        "rsvp_status": payload.rsvp_status,
        "confirmed_adults": adults,
        "confirmed_kids": kids,
        "dietary_pref": dietary_val,
        "submitted_at": now,
    }


def _require_sync_auth(request: Request, authorization: Optional[str]) -> None:
    if not verify_sync_access(request, authorization):
        raise HTTPException(status_code=401, detail="Unauthorized sync request")


@app.post("/internal/sync/guests")
def internal_sync_guests(
    payload: SyncGuestsPayload,
    request: Request,
    authorization: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    _require_sync_auth(request, authorization)
    now = utc_now_iso()
    meal_options = _parse_meal_options(payload.rsvp_meal_options)
    default_meal = payload.rsvp_default_meal.strip()
    if not default_meal or default_meal not in meal_options:
        default_meal = meal_options[0]

    with get_conn() as conn:
        conn.execute(
            "INSERT INTO public_config (key, value) VALUES ('family_signature', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (payload.family_signature.strip() or "Raut Family",),
        )
        conn.execute(
            "INSERT INTO public_config (key, value) VALUES ('rsvp_meal_options', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (", ".join(meal_options),),
        )
        conn.execute(
            "INSERT INTO public_config (key, value) VALUES ('rsvp_default_meal', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (default_meal,),
        )
        if payload.events:
            conn.execute(
                "INSERT INTO public_config (key, value) VALUES ('events_json', ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (json.dumps([ev.model_dump() for ev in payload.events], ensure_ascii=False),),
            )

        upserted = 0
        for g in payload.guests:
            if not is_valid_token_format(g.token):
                continue
            t_hash = hash_token(g.token)
            conn.execute(
                """
                INSERT INTO public_guests (
                    token_hash, guest_id, display_name, default_adults, default_kids,
                    invited_events_json, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(token_hash) DO UPDATE SET
                    display_name = excluded.display_name,
                    default_adults = excluded.default_adults,
                    default_kids = excluded.default_kids,
                    invited_events_json = excluded.invited_events_json,
                    updated_at = excluded.updated_at
                """,
                (
                    t_hash,
                    g.guest_id,
                    g.display_name.strip(),
                    g.default_adults,
                    g.default_kids,
                    json.dumps(g.invited_events),
                    now,
                ),
            )
            upserted += 1
            if g.rsvp_status in ALLOWED_RSVP_STATUSES:
                existing_pub = conn.execute(
                    "SELECT synced_to_admin FROM public_rsvp_responses WHERE token_hash = ?",
                    (t_hash,),
                ).fetchone()
                if not existing_pub or existing_pub["synced_to_admin"] == 1:
                    r_adults = 0 if g.rsvp_status == "Declined" else (g.confirmed_adults if g.confirmed_adults is not None else g.default_adults)
                    r_kids = 0 if g.rsvp_status == "Declined" else (g.confirmed_kids if g.confirmed_kids is not None else g.default_kids)
                    r_diet = (g.dietary_pref or default_meal).strip()
                    if r_diet not in meal_options:
                        r_diet = default_meal
                    r_note = (g.blessing_or_gift_note or "").strip()
                    conn.execute(
                        """
                        INSERT INTO public_rsvp_responses (
                            token_hash, guest_id, rsvp_status, confirmed_adults, confirmed_kids,
                            dietary_pref, blessing_or_gift_note, submitted_at, synced_to_admin
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)
                        ON CONFLICT(token_hash) DO UPDATE SET
                            rsvp_status = excluded.rsvp_status,
                            confirmed_adults = excluded.confirmed_adults,
                            confirmed_kids = excluded.confirmed_kids,
                            dietary_pref = excluded.dietary_pref,
                            blessing_or_gift_note = excluded.blessing_or_gift_note,
                            submitted_at = excluded.submitted_at,
                            synced_to_admin = 1
                        """,
                        (t_hash, g.guest_id, g.rsvp_status, r_adults, r_kids, r_diet, r_note, now),
                    )
            else:
                conn.execute(
                    "DELETE FROM public_rsvp_responses WHERE token_hash = ? AND synced_to_admin = 1",
                    (t_hash,),
                )

    return {"ok": True, "upserted": upserted}


@app.get("/internal/sync/responses")
def internal_sync_responses(
    request: Request,
    only_unsynced: bool = Query(True),
    authorization: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    _require_sync_auth(request, authorization)
    with get_conn() as conn:
        if only_unsynced:
            rows = conn.execute(
                "SELECT * FROM public_rsvp_responses WHERE synced_to_admin = 0 ORDER BY submitted_at ASC"
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM public_rsvp_responses ORDER BY submitted_at ASC"
            ).fetchall()
    return {"responses": [dict(r) for r in rows]}


@app.post("/internal/sync/ack")
def internal_sync_ack(
    payload: SyncAckPayload,
    request: Request,
    authorization: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    _require_sync_auth(request, authorization)
    if not payload.token_hashes:
        return {"ok": True, "acked": 0}
    with get_conn() as conn:
        placeholders = ",".join("?" for _ in payload.token_hashes)
        cur = conn.execute(
            f"UPDATE public_rsvp_responses SET synced_to_admin = 1 WHERE token_hash IN ({placeholders})",
            tuple(payload.token_hashes),
        )
    return {"ok": True, "acked": cur.rowcount}
