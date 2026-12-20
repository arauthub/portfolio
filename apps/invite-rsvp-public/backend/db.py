import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Dict, Iterator, List

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "rsvp_public.db"

DEFAULT_EVENTS: List[Dict[str, str]] = [
    {
        "slug": "birthday",
        "title": "Aarya's 5th Birthday",
        "title_mr": "आर्याचा पाचवा वाढदिवस",
        "date_text": "Friday, 25 December 2026",
        "time_text": "5:00 PM onwards",
        "venue_name": "Lakshminagar, Nimgaon Ketki, near Ram Dairy",
        "venue_address": "Lakshminagar, Nimgaon Ketki, near Ram Dairy",
        "maps_url": "https://maps.app.goo.gl/eLEp6Gechky5UNb77",
        "dress_code": "",
    },
    {
        "slug": "naming_ceremony",
        "title": "Baby's Naming Ceremony",
        "title_mr": "धाकट्या लेकीचा नामकरण सोहळा",
        "date_text": "Friday, 25 December 2026",
        "time_text": "5:00 PM onwards",
        "venue_name": "Lakshminagar, Nimgaon Ketki, near Ram Dairy",
        "venue_address": "Lakshminagar, Nimgaon Ketki, near Ram Dairy",
        "maps_url": "https://maps.app.goo.gl/eLEp6Gechky5UNb77",
        "dress_code": "",
    },
]


def get_db_path() -> Path:
    return Path(os.getenv("RSVP_DB_PATH", str(DEFAULT_DB_PATH)))


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    db_path = get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS public_guests (
                token_hash TEXT PRIMARY KEY,
                guest_id INTEGER NOT NULL,
                display_name TEXT NOT NULL,
                default_adults INTEGER NOT NULL DEFAULT 2,
                default_kids INTEGER NOT NULL DEFAULT 0,
                invited_events_json TEXT NOT NULL DEFAULT '["birthday","naming_ceremony"]',
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS public_rsvp_responses (
                token_hash TEXT PRIMARY KEY,
                guest_id INTEGER NOT NULL,
                rsvp_status TEXT NOT NULL,
                confirmed_adults INTEGER NOT NULL DEFAULT 0,
                confirmed_kids INTEGER NOT NULL DEFAULT 0,
                dietary_pref TEXT NOT NULL DEFAULT 'Veg',
                blessing_or_gift_note TEXT NOT NULL DEFAULT '',
                submitted_at TEXT NOT NULL,
                synced_to_admin INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS public_config (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )
        defaults = {
            "family_signature": "Raut Family",
            "rsvp_meal_options": "Veg",
            "rsvp_default_meal": "Veg",
            "events_json": json.dumps(DEFAULT_EVENTS, ensure_ascii=False),
        }
        for k, v in defaults.items():
            conn.execute(
                "INSERT OR IGNORE INTO public_config (key, value) VALUES (?, ?)",
                (k, v),
            )
