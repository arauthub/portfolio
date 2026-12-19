# Technical Design Document — Celebration Invite Tracker (`apps/invite-tracker`)

## 1. Overview
A lightweight, Docker-ready fullstack web application for tracking invitations, RSVPs, expected vs confirmed headcounts, and WhatsApp delivery across **Aarya's 5th Birthday** and **Naming Ceremony (Namkaran)** — **Raut Family (राऊत परिवार)**.

## 2. Architecture

```text
Browser / Mobile PWA (HTML5 + CSS3 + Vanilla JS)
        │  REST / JSON + Multipart CSV / Card Uploads
        ▼
FastAPI Backend (Python 3.12, Uvicorn)
  ├── backend/phone.py       E.164 normalization (+91 default) & duplicate check
  ├── backend/templates.py   Marathi & English placeholder renderer
  ├── backend/whatsapp.py    Hybrid adapter: wa.me, web.whatsapp.com (emoji-safe),
  │                          api.whatsapp.com & optional Meta WhatsApp Cloud API
  ├── backend/db.py          SQLite schema, WAL mode, idempotent seeds
  └── backend/main.py        REST API, bulk-send orchestration, webhooks, static UI
        │
        ▼
Bundled Default Assets: ./assets/
  ├── invite-card.jpg        Latest Marathi invitation card image (committed)
  └── invite-card-en.jpg     Latest English invitation card image (committed)

Persistent Volume: ./data/
  ├── invites.db             SQLite database (gitignored)
  └── invite-card*.jpg       Optional runtime override uploaded via UI (gitignored)
```

## 3. Data Model (SQLite)
- `events` — separate metadata per ceremony (`birthday`, `naming_ceremony`: title, honoree, date, time, venue, address, `maps_url`, `e_invite_url`, dress code).
- `guests` — family profile, raw & normalized E.164 mobile (`whatsapp_digits` indexed for duplicate warnings), group, host side, pax defaults, dietary preference, city/outstation, channel & printed card status.
- `invitations` — per Guest × Event row (`is_invited`, `invite_status`, `rsvp_status`, confirmed adults/kids, `sent_at`, `reminder_sent_at`, `attended`, `blessing_or_gift_note`).
- `message_templates` — 10 seeded Marathi + English templates (`both`, `birthday`, `naming_ceremony`, `reminder`, `thank_you`) with optional Meta-approved `wa_template_name`.
- `send_logs` — complete audit log of single and bulk sends across `wa_me` and `cloud_api` providers.
- `settings` — `default_country_code`, `family_signature`, `combined_invite_preference`.

## 4. WhatsApp Delivery Strategy
1. **Direct WhatsApp Web (`web.whatsapp.com/send`):** Default on desktop — skips the `wa.me` redirect hop that can strip 4-byte UTF-8 emojis (`🌸 📅 🕔 📍 ❤️`).
2. **WhatsApp App (`wa.me` / `api.whatsapp.com/send`):** Mobile-friendly click-to-chat fallback.
3. **Multi-Send (`POST /api/whatsapp/bulk-send`):**
   - In `wa_me` mode: prepares personalized messages for all selected guests, opens up to 5 tabs per click, logs statuses, and exposes per-guest `Open ↗` fallback links. Also includes **Copy Broadcast Numbers + Text** for phone Broadcast Lists.
   - In `cloud_api` mode: paced server-side dispatch (`delay_ms`) via Meta Graph API with webhook updates (`GET/POST /api/webhooks/whatsapp`) for `Delivered` / `Read` / `Failed` statuses.

## 5. Security, Privacy & Deployment
- Local SQLite database (`data/invites.db`), uploaded card images (`data/`), and `.env` are excluded from Git (`.gitignore`) and Docker build context (`.dockerignore`).
- Docker runtime runs on `python:3.12-slim` as non-root `appuser` with a built-in `/api/health` healthcheck and bind-mounted `./data:/app/data`.
- Site metadata sets `<meta name="robots" content="noindex, nofollow">` so personal guest trackers are not indexed if deployed behind a reverse proxy.

## 6. Verification
- Automated suite (`pytest -v` in `tests/test_app.py`): 6 tests covering phone normalization, Marathi/English template rendering, emoji-safe URL encoding, duplicate phone rejection/override, CSV import/export, mocked Meta Cloud API + webhook updates, and bulk send.
- Frontend JS syntax check: `node --check frontend/app.js`.
- Container config validation: `docker compose config`.
