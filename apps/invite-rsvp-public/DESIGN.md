# Technical Design — Invite RSVP Public Collector

## Architecture Overview
`invite-rsvp-public` decouples the internet-facing RSVP form from the private `invite-tracker` administration system.

```
[Guest Browser] ──HTTPS──▶ [invite-rsvp-public :8020] (Isolated DB: rsvp_public.db)
                                    ▲
                                    │ Authenticated Bearer Sync (/internal/sync/*)
                                    │ (Sanitized tokens in, RSVP responses out)
[Admin Browser] ──Private──▶ [invite-tracker :8010]   (Private DB: invites.db + PII)
```

## Key Design Decisions
1. **Isolated Public Database (`data/rsvp_public.db`):**
   - `public_guests`: keyed by `token_hash` (HMAC-SHA256 of the signed token), storing `guest_id`, `display_name`, `default_adults`, `default_kids`, `invited_events_json`.
   - `public_rsvp_responses`: stores a single unified response (`rsvp_status`, `confirmed_adults`, `confirmed_kids`, `dietary_pref`, `blessing_or_gift_note`, `synced_to_admin`).
   - `public_config`: stores non-sensitive display settings (`family_signature`, `rsvp_meal_options`, `rsvp_default_meal`, `events_json`).
2. **Defense-in-Depth on Public Routes:**
   - **No Enumeration:** Guest IDs are never sequential in URLs without an HMAC signature; `/api/rsvp/lookup` is omitted.
   - **Rate Limiting:** Per-IP sliding-window limiter (`RATE_LIMIT_GET_PER_MIN`, `RATE_LIMIT_POST_PER_MIN`).
   - **Bot Protection:** Hidden honeypot field (`website`) validated server-side.
   - **Security Headers:** `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Cache-Control: no-store` on API responses.
3. **Unified Celebration Response:**
   - Instead of requiring separate responses per ceremony, the guest sees one combined celebration card and submits one attendance status, headcount, meal preference, and note.
