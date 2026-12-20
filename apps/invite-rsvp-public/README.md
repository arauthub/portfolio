# Invite RSVP Public Collector

Standalone, security-hardened public RSVP service for **Raut Family Celebration** (Aarya's 5th Birthday & Naming Ceremony).

## Security Isolation
- **Zero Admin Surface:** No `/login`, no guest list endpoints, and no mobile-number lookup (`/api/rsvp/lookup` is removed to prevent enumeration).
- **Zero Guest PII:** Stores only `token_hash`, `display_name`, default headcounts, and the guest's RSVP response in an isolated SQLite database (`data/rsvp_public.db`). Phone numbers and emails never leave the private `invite-tracker` app.
- **Unified Single Response:** Guests submit one combined RSVP (attendance, adults/kids headcount, meal preference, and blessings) covering both ceremonies together.
- **Hardened Public Controls:** Unguessable guest RSVP tokens, per-IP sliding-window rate limiting, honeypot bot trap, optional `RSVP_OPEN` / `RSVP_CUTOFF_DATE` cutoff, and strict security headers (`Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`).
- **Authenticated Sync Bridge:** Private `invite-tracker` pushes sanitized guest tokens and pulls RSVP responses via `/internal/sync/*` using `Authorization: Bearer <RSVP_SYNC_TOKEN>`. Set the same token in both apps.

## Quick Start
```bash
cp .env.example .env
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn backend.main:app --host 0.0.0.0 --port 8020
```
