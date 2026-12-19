# Celebration Invite Tracker (Birthday & Naming Ceremony)

A lightweight, private, local web application to manage guest lists, RSVPs, headcounts, and **WhatsApp invite sending** across both **Daughter's Birthday** and **Naming Ceremony (Namkaran)** — built with **Python FastAPI + SQLite + zero-build HTML/CSS/JS**.

## Key Features

- **Dual-Event Support:** Track separate dates, times, venues, Google Maps links, dress codes, and hosted e-invite card URLs for **Naming Ceremony** and **Daughter's Birthday**. Invite each guest to one event or both.
- **Smart Combined Invites:** Automatically detects guests invited to both events and prepares a single warm combined WhatsApp message (configurable to separate invites in **Templates & Events**).
- **`+91` Phone Normalization & Duplicate Warnings:** Live validation converts `98765 43210`, `09876543210`, or `+919876543210` into E.164 format (`+919876543210`), supports international numbers, and blocks accidental duplicate numbers (with an explicit override checkbox for shared family phones).
- **Hybrid WhatsApp Triggering:**
  - **Default (`wa.me` Click-to-Chat):** Free, zero Meta setup, zero ban risk. Includes a dedicated **WhatsApp Queue** stepper (`Open in WhatsApp` → `Mark Sent & Next`) to blast through guests rapidly.
  - **Optional Meta WhatsApp Cloud API:** Pluggable adapter + webhook endpoint (`/api/webhooks/whatsapp`) for fully automated delivery and `Delivered` / `Read` status updates once credentials are added to `.env`.
- **Dashboard & Logistics:** Expected vs confirmed adults/kids, per-event progress bars, dietary headcount, host side & group breakdowns, printed card tracking, RSVP reminder queue (3+ days pending), day-of check-in toggle, and blessing/gift notes.
- **CSV Import/Export & JSON Backup:** Preview-validated CSV import with duplicate skipping (`sample_guests.csv` included), plus one-click CSV and full JSON backup exports.
- **Privacy First:** Guest data lives locally in `data/invites.db` (gitignored).

## Quick Start (Docker — Recommended)

```bash
cd apps/invite-tracker
docker compose up -d --build
```

Open **http://127.0.0.1:8010** in your browser (or your machine's local IP on your phone over Wi-Fi).
Default login credentials (change in `.env` before deploying publicly): username **`admin`**, passcode **`raut2026`** (set `AUTH_ENABLED=false` to disable login locally). `/api/card-image` stays public so guests can open shared card links without signing in.
To enable **Continue with Google**, set `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and `AUTH_ALLOWED_EMAILS` in `.env` (add `<your-origin>/api/auth/google/callback` as an authorized redirect URI in Google Cloud Console).
The latest Marathi and English invitation cards are bundled in `assets/` out of the box. Your SQLite database and any runtime card replacements persist in `./data` (mounted into `/app/data` and gitignored so guest phone numbers are never committed).

To stop the container:
```bash
docker compose down
```

## Quick Start (Local Python)

```bash
cd apps/invite-tracker
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8010
```

Open **http://127.0.0.1:8010** in your browser.

## Optional: Enable Meta WhatsApp Cloud API

1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
2. Fill in `WHATSAPP_PROVIDER=cloud_api`, `META_WA_ACCESS_TOKEN`, `META_WA_PHONE_NUMBER_ID`, and `META_WA_VERIFY_TOKEN`.
3. Configure your Meta webhook URL to `https://<your-tunnel-or-domain>/api/webhooks/whatsapp`.
4. Add your Meta-approved template names in **Templates & Events** so messages can be sent outside the 24-hour customer window.

## Running Tests

```bash
source .venv/bin/activate
pytest -v
```
