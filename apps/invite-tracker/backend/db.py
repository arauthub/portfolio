"""SQLite database schema, connection management, and seed data."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "invites.db"

GROUP_CATEGORIES = ("Family", "Relatives", "Friends", "Office", "Neighbors", "VIP", "Other")
HOST_SIDES = ("Maternal", "Paternal", "Both", "Friends/Work")
INVITED_WITH_OPTIONS = ("Single", "Couple", "Family")
DIETARY_PREFS = ("Unknown", "Veg", "Non-Veg", "Jain", "Mixed")
INVITE_CHANNELS = ("WhatsApp", "Printed Card", "Both", "Call")
PRINTED_CARD_STATUSES = ("Not Needed", "Pending", "Handed Over", "Couriered")
INVITE_STATUSES = ("Not Sent", "Queued", "Opened in WA", "Sent", "Delivered", "Read", "Failed")
RSVP_STATUSES = ("Pending", "Confirmed", "Declined", "Maybe")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def get_db_path() -> Path:
    env_path = os.getenv("INVITE_DB_PATH", "").strip()
    if env_path:
        return Path(env_path)
    return DEFAULT_DB_PATH


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    db_path = get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    honoree_name TEXT NOT NULL DEFAULT 'Our Little Princess',
    event_date TEXT NOT NULL DEFAULT '',
    start_time TEXT NOT NULL DEFAULT '',
    end_time TEXT NOT NULL DEFAULT '',
    venue_name TEXT NOT NULL DEFAULT '',
    venue_address TEXT NOT NULL DEFAULT '',
    maps_url TEXT NOT NULL DEFAULT '',
    e_invite_url TEXT NOT NULL DEFAULT '',
    dress_code TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS guests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    salutation TEXT NOT NULL DEFAULT '',
    mobile_raw TEXT NOT NULL DEFAULT '',
    whatsapp_e164 TEXT,
    whatsapp_digits TEXT,
    email TEXT NOT NULL DEFAULT '',
    group_category TEXT NOT NULL DEFAULT 'Family',
    host_side TEXT NOT NULL DEFAULT 'Both',
    invited_with TEXT NOT NULL DEFAULT 'Family',
    default_adults INTEGER NOT NULL DEFAULT 2,
    default_kids INTEGER NOT NULL DEFAULT 0,
    dietary_pref TEXT NOT NULL DEFAULT 'Unknown',
    city TEXT NOT NULL DEFAULT '',
    outstation INTEGER NOT NULL DEFAULT 0,
    invite_channel TEXT NOT NULL DEFAULT 'WhatsApp',
    printed_card_status TEXT NOT NULL DEFAULT 'Not Needed',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_guests_whatsapp_digits ON guests(whatsapp_digits);

CREATE TABLE IF NOT EXISTS invitations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    guest_id INTEGER NOT NULL,
    event_id INTEGER NOT NULL,
    is_invited INTEGER NOT NULL DEFAULT 1,
    invite_status TEXT NOT NULL DEFAULT 'Not Sent',
    rsvp_status TEXT NOT NULL DEFAULT 'Pending',
    confirmed_adults INTEGER,
    confirmed_kids INTEGER,
    sent_at TEXT,
    reminder_sent_at TEXT,
    rsvp_updated_at TEXT,
    attended INTEGER NOT NULL DEFAULT 0,
    checked_in_at TEXT,
    blessing_or_gift_note TEXT NOT NULL DEFAULT '',
    UNIQUE(guest_id, event_id),
    FOREIGN KEY (guest_id) REFERENCES guests(id) ON DELETE CASCADE,
    FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS message_templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    event_scope TEXT NOT NULL,
    body TEXT NOT NULL,
    wa_template_name TEXT NOT NULL DEFAULT '',
    is_default INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS send_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    guest_id INTEGER NOT NULL,
    event_scope TEXT NOT NULL,
    template_id INTEGER,
    provider TEXT NOT NULL,
    recipient_e164 TEXT NOT NULL,
    rendered_message TEXT NOT NULL,
    wa_url TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL,
    provider_message_id TEXT NOT NULL DEFAULT '',
    error_detail TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (guest_id) REFERENCES guests(id) ON DELETE CASCADE,
    FOREIGN KEY (template_id) REFERENCES message_templates(id) ON DELETE SET NULL
);
"""


DEFAULT_EVENTS = [
    {
        "slug": "birthday",
        "title": "आर्याचा पाचवा वाढदिवस",
        "honoree_name": "आर्या",
        "event_date": "2026-12-25",
        "start_time": "17:00",
        "end_time": "",
        "venue_name": "लक्ष्मीनगर, निमगाव केतकी",
        "venue_address": "राम डेअरीजवळ, निमगाव केतकी",
        "maps_url": "https://maps.app.goo.gl/eLEp6Gechky5UNb77",
        "e_invite_url": "https://invite.129-153-31-130.sslip.io/api/card-image?lang=mr&v=1797657236",
        "dress_code": "",
        "notes": "सायंकाळी ५ वाजल्यापासून",
    },
    {
        "slug": "naming_ceremony",
        "title": "धाकट्या लेकीचा नामकरण सोहळा",
        "honoree_name": "आर्या व आमची धाकटी लेक",
        "event_date": "2026-12-25",
        "start_time": "17:00",
        "end_time": "",
        "venue_name": "लक्ष्मीनगर, निमगाव केतकी",
        "venue_address": "राम डेअरीजवळ, निमगाव केतकी",
        "maps_url": "https://maps.app.goo.gl/eLEp6Gechky5UNb77",
        "e_invite_url": "https://invite.129-153-31-130.sslip.io/api/card-image?lang=mr&v=1797657236",
        "dress_code": "",
        "notes": "सायंकाळी ५ वाजल्यापासून",
    },
]

DEFAULT_TEMPLATES = [
    {
        "name": "स्नेह निमंत्रण (वाढदिवस + नामकरण सोहळा)",
        "event_scope": "both",
        "is_default": 1,
        "body": (
            "🌸 *स्नेह निमंत्रण* 🌸\n\n"
            "सस्नेह नमस्कार *{{greeting}}*, 🙏\n\n"
            "आपल्या स्नेहाने व आशीर्वादाने आमच्या कुटुंबाचा आनंद द्विगुणित व्हावा, म्हणून "
            "आपणास सहकुटुंब आग्रहाचे व नम्र निमंत्रण:\n\n"
            "🎂 *\"आमची ज्येष्ठ लेक आर्या हिचा पाचवा वाढदिवस\"*\n"
            "आणि\n"
            "👶 *\"आमच्या धाकट्या लेकीचा नामकरण सोहळा\"*\n\n"
            "या दोन्ही मंगल सोहळ्यांना आपण सहकुटुंब उपस्थित राहून, आर्या व आमच्या धाकट्या लेकीस "
            "भरभरून शुभाशीर्वाद द्यावेत, ही नम्र विनंती.\n\n"
            "📅 *शुक्रवार, २५ डिसेंबर २०२६.*\n"
            "🕔 *सायंकाळी ५:०० वाजल्यापासून.*\n"
            "📍 *स्थळ:* लक्ष्मीनगर, निमगाव केतकी, राम डेअरीजवळ.\n"
            "{{maps_line}}"
            "{{e_invite_line}}\n"
            "आपल्या स्नेहपूर्ण उपस्थितीची व आशीर्वादाची नम्र प्रतीक्षा,\n"
            "*{{family_signature}}* 🙏❤️"
        ),
    },
    {
        "name": "आर्याचा पाचवा वाढदिवस निमंत्रण",
        "event_scope": "birthday",
        "is_default": 1,
        "body": (
            "🌸 *स्नेह निमंत्रण* 🌸\n\n"
            "सस्नेह नमस्कार *{{greeting}}*, 🙏\n\n"
            "आपल्या आशीर्वादाने व स्नेहपूर्ण उपस्थितीने आर्याच्या आनंदात भर पडावी, म्हणून "
            "आपणास सहकुटुंब आग्रहाचे व नम्र निमंत्रण:\n\n"
            "🎂 *\"आमची ज्येष्ठ लेक आर्या हिचा पाचवा वाढदिवस\"*\n\n"
            "या आनंद सोहळ्याला आपण सहकुटुंब उपस्थित राहून, आर्यास भरभरून शुभाशीर्वाद द्यावेत, "
            "ही नम्र विनंती.\n\n"
            "📅 *शुक्रवार, २५ डिसेंबर २०२६.*\n"
            "🕔 *सायंकाळी ५:०० वाजल्यापासून.*\n"
            "📍 *स्थळ:* लक्ष्मीनगर, निमगाव केतकी, राम डेअरीजवळ.\n"
            "{{maps_line}}"
            "{{e_invite_line}}\n"
            "आपल्या स्नेहपूर्ण उपस्थितीची व आशीर्वादाची नम्र प्रतीक्षा,\n"
            "*{{family_signature}}* 🙏❤️"
        ),
    },
    {
        "name": "नामकरण सोहळा निमंत्रण",
        "event_scope": "naming_ceremony",
        "is_default": 1,
        "body": (
            "🌸 *स्नेह निमंत्रण* 🌸\n\n"
            "सस्नेह नमस्कार *{{greeting}}*, 🙏\n\n"
            "वडिलधाऱ्यांच्या व ईश्वराच्या आशीर्वादाने, आमच्या धाकट्या लेकीच्या मंगल सोहळ्यासाठी "
            "आपणास सहकुटुंब आग्रहाचे व नम्र निमंत्रण:\n\n"
            "👶 *\"आमच्या धाकट्या लेकीचा नामकरण सोहळा\"*\n\n"
            "या मंगल सोहळ्याला आपण सहकुटुंब उपस्थित राहून, आमच्या चिमुकलीला "
            "भरभरून शुभाशीर्वाद द्यावेत, ही नम्र विनंती.\n\n"
            "📅 *शुक्रवार, २५ डिसेंबर २०२६.*\n"
            "🕔 *सायंकाळी ५:०० वाजल्यापासून.*\n"
            "📍 *स्थळ:* लक्ष्मीनगर, निमगाव केतकी, राम डेअरीजवळ.\n"
            "{{maps_line}}"
            "{{e_invite_line}}\n"
            "आपल्या स्नेहपूर्ण उपस्थितीची व आशीर्वादाची नम्र प्रतीक्षा,\n"
            "*{{family_signature}}* 🙏❤️"
        ),
    },
    {
        "name": "स्नेहपूर्ण आठवण (RSVP Reminder)",
        "event_scope": "reminder",
        "is_default": 1,
        "body": (
            "सस्नेह नमस्कार *{{greeting}}*, 🙏\n\n"
            "एक स्नेहपूर्ण व नम्र आठवण — *\"आर्याचा पाचवा वाढदिवस\"* आणि "
            "*\"धाकट्या लेकीचा नामकरण सोहळा\"* जवळ आला आहे.\n\n"
            "📅 *शुक्रवार, २५ डिसेंबर २०२६.*\n"
            "🕔 *सायंकाळी ५:०० वाजल्यापासून.*\n"
            "📍 *स्थळ:* लक्ष्मीनगर, निमगाव केतकी, राम डेअरीजवळ.\n"
            "{{maps_line}}\n"
            "आपण सहकुटुंब येत आहात ना, हे कृपया आपल्या सोयीने कळवावे, ही नम्र विनंती. "
            "आपल्या स्वागतासाठी आम्ही आतुरतेने वाट पाहत आहोत. 🙏❤️\n\n"
            "आपलेच,\n"
            "*{{family_signature}}*"
        ),
    },
    {
        "name": "मनःपूर्वक धन्यवाद (Thank You)",
        "event_scope": "thank_you",
        "is_default": 1,
        "body": (
            "सस्नेह नमस्कार *{{greeting}}*, 🙏❤️\n\n"
            "*\"आर्याचा पाचवा वाढदिवस\"* आणि *\"आमच्या धाकट्या लेकीचा नामकरण सोहळा\"* या दोन्ही "
            "सोहळ्यांना आपण सहकुटुंब उपस्थित राहून, दिलेल्या प्रेमाबद्दल व शुभाशीर्वादांबद्दल "
            "आम्ही आपले मनःपूर्वक ऋणी आहोत.\n\n"
            "आपल्या स्नेहाबद्दल व सदिच्छांबद्दल, खूप खूप धन्यवाद! 🌸\n\n"
            "आपलेच,\n"
            "*{{family_signature}}*"
        ),
    },
    {
        "name": "Warm Invitation (English — Birthday + Naming Ceremony)",
        "event_scope": "both",
        "is_default": 0,
        "body": (
            "🌸 *Warm Invitation* 🌸\n\n"
            "Dear *{{greeting}}*, 🙏\n\n"
            "With the blessings of elders and the Almighty, we humbly and cordially invite you "
            "and your family to grace two cherished occasions with us:\n\n"
            "🎂 *\"Our Elder Daughter Aarya's 5th Birthday\"*\n"
            "and\n"
            "👶 *\"Our Younger Daughter's Naming Ceremony\"*\n\n"
            "We earnestly request your gracious presence with your family to bless Aarya and our little one "
            "on this auspicious occasion.\n\n"
            "📅 *Friday, 25 December 2026.*\n"
            "🕔 *5:00 PM onwards.*\n"
            "📍 *Venue:* Laxminagar, Nimgaon Ketki, Near Ram Dairy.\n"
            "{{maps_line}}"
            "{{e_invite_line}}\n"
            "Humbly awaiting your gracious presence & blessings,\n"
            "*Raut Family* 🙏❤️"
        ),
    },
    {
        "name": "Aarya's 5th Birthday Invitation (English)",
        "event_scope": "birthday",
        "is_default": 0,
        "body": (
            "🌸 *Warm Invitation* 🌸\n\n"
            "Dear *{{greeting}}*, 🙏\n\n"
            "With immense joy and warmth, we humbly and cordially invite you and your family "
            "to bless our daughter on:\n\n"
            "🎂 *\"Our Elder Daughter Aarya's 5th Birthday\"*\n\n"
            "We earnestly request your gracious presence with your family to shower your "
            "blessings on Aarya.\n\n"
            "📅 *Friday, 25 December 2026.*\n"
            "🕔 *5:00 PM onwards.*\n"
            "📍 *Venue:* Laxminagar, Nimgaon Ketki, Near Ram Dairy.\n"
            "{{maps_line}}"
            "{{e_invite_line}}\n"
            "Humbly awaiting your gracious presence & blessings,\n"
            "*Raut Family* 🙏❤️"
        ),
    },
    {
        "name": "Naming Ceremony Invitation (English)",
        "event_scope": "naming_ceremony",
        "is_default": 0,
        "body": (
            "🌸 *Warm Invitation* 🌸\n\n"
            "Dear *{{greeting}}*, 🙏\n\n"
            "With the blessings of elders and the Almighty, we humbly and cordially invite you "
            "and your family to grace:\n\n"
            "👶 *\"Our Younger Daughter's Naming Ceremony\"*\n\n"
            "We earnestly request your gracious presence with your family to bless our little one "
            "on this sacred occasion.\n\n"
            "📅 *Friday, 25 December 2026.*\n"
            "🕔 *5:00 PM onwards.*\n"
            "📍 *Venue:* Laxminagar, Nimgaon Ketki, Near Ram Dairy.\n"
            "{{maps_line}}"
            "{{e_invite_line}}\n"
            "Humbly awaiting your gracious presence & blessings,\n"
            "*Raut Family* 🙏❤️"
        ),
    },
    {
        "name": "Friendly RSVP Reminder (English)",
        "event_scope": "reminder",
        "is_default": 0,
        "body": (
            "Dear *{{greeting}}*, 🙏\n\n"
            "A polite and warm reminder — *\"Aarya's 5th Birthday\"* and "
            "*\"our younger daughter's Naming Ceremony\"* are approaching soon.\n\n"
            "📅 *Friday, 25 December 2026.*\n"
            "🕔 *5:00 PM onwards.*\n"
            "📍 *Venue:* Laxminagar, Nimgaon Ketki, Near Ram Dairy.\n"
            "{{maps_line}}\n"
            "We would be deeply grateful if you could kindly confirm your presence at your convenience, "
            "so we may welcome you and your family warmly. ❤️\n\n"
            "With warm regards,\n"
            "*Raut Family*"
        ),
    },
    {
        "name": "Thank You Message (English)",
        "event_scope": "thank_you",
        "is_default": 0,
        "body": (
            "Dear *{{greeting}}*, 🙏❤️\n\n"
            "We are truly grateful to you and your family for gracing "
            "*\"Aarya's 5th Birthday\"* and *\"our younger daughter's Naming Ceremony\"* "
            "with your presence, love, and blessings.\n\n"
            "Thank you sincerely from the bottom of our hearts! 🌸\n\n"
            "With warmth & gratitude,\n"
            "*Raut Family*"
        ),
    },
]

DEFAULT_SETTINGS = {
    "default_country_code": os.getenv("DEFAULT_COUNTRY_CODE", "91").strip() or "91",
    "family_signature": "राऊत परिवार",
    "combined_invite_preference": "combined",
}


def init_db() -> None:
    now = utc_now_iso()
    with get_conn() as conn:
        conn.executescript(SCHEMA_SQL)

        for key, value in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value, updated_at) VALUES (?, ?, ?)",
                (key, value, now),
            )

        for event in DEFAULT_EVENTS:
            conn.execute(
                """
                INSERT OR IGNORE INTO events (
                    slug, title, honoree_name, event_date, start_time, end_time,
                    venue_name, venue_address, maps_url, e_invite_url, dress_code, notes, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event["slug"],
                    event["title"],
                    event["honoree_name"],
                    event["event_date"],
                    event["start_time"],
                    event["end_time"],
                    event["venue_name"],
                    event["venue_address"],
                    event["maps_url"],
                    event["e_invite_url"],
                    event["dress_code"],
                    event["notes"],
                    now,
                ),
            )

        existing_tpl = conn.execute("SELECT COUNT(*) FROM message_templates").fetchone()[0]
        if existing_tpl == 0:
            for tpl in DEFAULT_TEMPLATES:
                conn.execute(
                    """
                    INSERT INTO message_templates (name, event_scope, body, wa_template_name, is_default, updated_at)
                    VALUES (?, ?, ?, '', ?, ?)
                    """,
                    (tpl["name"], tpl["event_scope"], tpl["body"], tpl["is_default"], now),
                )
