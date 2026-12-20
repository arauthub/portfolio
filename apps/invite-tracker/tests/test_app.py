"""Tests for Event Invite Tracker backend."""

from __future__ import annotations

import importlib
import io
import os
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from backend.phone import normalize_phone
from backend.templates import format_salutation, render_message
from backend.whatsapp import build_wa_me_url, build_wa_web_url


def test_phone_normalization():
    r1 = normalize_phone("98765 43210", "91")
    assert r1.valid is True
    assert r1.e164 == "+919876543210"
    assert r1.digits == "919876543210"

    r2 = normalize_phone("09876543210", "91")
    assert r2.valid is True
    assert r2.e164 == "+919876543210"

    r3 = normalize_phone("+1 (415) 555-0198", "91")
    assert r3.valid is True
    assert r3.e164 == "+14155550198"

    r4 = normalize_phone("00971501234567", "91")
    assert r4.valid is True
    assert r4.e164 == "+971501234567"

    r_bad = normalize_phone("12345", "91")
    assert r_bad.valid is False

    r_in_bad = normalize_phone("1234567890", "91")
    assert r_in_bad.valid is False


def test_template_rendering_and_wa_url():
    events = {
        "birthday": {
            "title": "Aarohi's 1st Birthday",
            "honoree_name": "Aarohi",
            "event_date": "2027-02-14",
            "start_time": "17:00",
            "end_time": "21:00",
            "venue_name": "Garden Lawn",
            "venue_address": "FC Road, Pune",
            "maps_url": "https://maps.google.com/?q=pune",
            "e_invite_url": "https://example.com/card.jpg",
            "dress_code": "Pastel",
        },
        "naming_ceremony": {
            "title": "Namkaran Ceremony",
            "honoree_name": "Aarohi",
            "event_date": "2027-02-14",
            "start_time": "10:30",
            "end_time": "13:00",
            "venue_name": "Rosewood Hall",
            "venue_address": "",
            "maps_url": "",
            "e_invite_url": "",
            "dress_code": "Ethnic",
        },
    }
    msg = render_message(
        "Hello {{greeting}}!\n{{events_block}}\n{{e_invite_line}}From {{family_signature}}",
        {"salutation": "Mr. & Mrs.", "full_name": "Deshmukh"},
        events,
        "both",
        "Raut Family",
    )
    assert "Mr. & Mrs. Deshmukh" in msg
    assert "Namkaran Ceremony" in msg
    assert "Aarohi's 1st Birthday" in msg
    assert "https://example.com/card.jpg" in msg
    assert "Raut Family" in msg

    url = build_wa_me_url("919876543210", msg)
    assert url.startswith("https://wa.me/919876543210?text=")
    assert "Aarohi" in url

    web_url = build_wa_web_url("919876543210", "🌸 स्नेह निमंत्रण ❤️")
    assert web_url.startswith("https://web.whatsapp.com/send?phone=919876543210&text=")
    assert "%F0%9F%8C%B8" in web_url  # 🌸
    assert "%E2%9D%A4%EF%B8%8F" in web_url  # ❤️

    mr_msg = render_message(
        "नमस्कार {{greeting}} 🙏\n{{maps_line}}{{e_invite_line}}",
        {"salutation": "", "full_name": "पाटील परिवार"},
        events,
        "birthday",
        "राऊत परिवार",
    )
    assert "🗺️ https://maps.google.com/?q=pune" in mr_msg
    assert "💌 निमंत्रण पत्रिका:\nhttps://example.com/card.jpg" in mr_msg
    assert "*Map:*" not in mr_msg

    # Language-aware e-invite URL switching (lang=mr <-> lang=en)
    lang_events = {
        "birthday": {
            **events["birthday"],
            "e_invite_url": "https://invite.129-153-31-130.sslip.io/api/card-image?lang=mr&v=1797657236",
        },
        "naming_ceremony": {
            **events["naming_ceremony"],
            "e_invite_url": "https://invite.129-153-31-130.sslip.io/api/card-image?lang=mr&v=1797657236",
        },
    }
    en_lang_msg = render_message(
        "Dear *{{greeting}}*,\n{{e_invite_line}}",
        {"salutation": "Mr.", "full_name": "Raut"},
        lang_events,
        "both",
        "Raut Family",
    )
    assert "lang=en&v=1797657236" in en_lang_msg
    mr_lang_msg = render_message(
        "सस्नेह नमस्कार *{{greeting}}*,\n{{e_invite_line}}",
        {"salutation": "श्री.", "full_name": "राऊत"},
        lang_events,
        "both",
        "राऊत परिवार",
    )
    assert "lang=mr&v=1797657236" in mr_lang_msg

    # Language-aware RSVP URL rendering
    en_rsvp_msg = render_message(
        "Hello {{greeting}},\n{{rsvp_line}}",
        {"salutation": "Mr.", "full_name": "Raut"},
        lang_events,
        "both",
        "Raut Family",
        rsvp_url="https://invite.example.com/rsvp/1-abc123?lang=mr",
    )
    assert "Kindly confirm your RSVP:" in en_rsvp_msg
    assert "https://invite.example.com/rsvp/1-abc123?lang=en" in en_rsvp_msg

    mr_rsvp_msg = render_message(
        "नमस्कार {{greeting}},\n{{rsvp_line}}",
        {"salutation": "श्री.", "full_name": "राऊत"},
        lang_events,
        "both",
        "राऊत परिवार",
        rsvp_url="https://invite.example.com/rsvp/1-abc123",
    )
    assert "कृपया तुमची उपस्थिती कळवा (RSVP):" in mr_rsvp_msg
    assert "https://invite.example.com/rsvp/1-abc123?lang=mr" in mr_rsvp_msg


def test_salutation_formatting(client: TestClient):
    assert format_salutation("Mr") == "Mr."
    assert format_salutation("Mr.") == "Mr."
    assert format_salutation("Mr..") == "Mr."
    assert format_salutation("Mrs") == "Mrs."
    assert format_salutation("Mr & Mrs") == "Mr. & Mrs."
    assert format_salutation("dr") == "dr."
    assert format_salutation("श्री व सौ") == "श्री. व सौ."
    assert format_salutation("डॉ") == "डॉ."
    assert format_salutation("Uncle") == "Uncle"
    assert format_salutation("Uncle & Aunty") == "Uncle & Aunty"
    assert format_salutation("") == ""

    resp = client.post(
        "/api/guests",
        json={"salutation": "Mr & Mrs", "full_name": "Deshmukh", "mobile_raw": "9812345678"},
    )
    assert resp.status_code == 201
    g = resp.json()
    assert g["salutation"] == "Mr. & Mrs."

    prev = client.post("/api/whatsapp/preview", json={"guest_id": g["id"], "scope": "both"})
    assert prev.status_code == 200
    assert "Mr. & Mrs. Deshmukh" in prev.json()["rendered_message"]


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_invites.db"
    monkeypatch.setenv("INVITE_DB_PATH", str(db_file))
    monkeypatch.setenv("WHATSAPP_PROVIDER", "wa_me")
    monkeypatch.setenv("AUTH_ENABLED", "false")
    monkeypatch.delenv("META_WA_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("META_WA_PHONE_NUMBER_ID", raising=False)

    import backend.main as main_mod

    importlib.reload(main_mod)
    main_mod.init_db()
    return TestClient(main_mod.app)


def test_full_guest_duplicate_and_whatsapp_flow(client: TestClient):
    # Check health & events
    assert client.get("/api/health").status_code == 200
    events = client.get("/api/events").json()
    assert {e["slug"] for e in events} == {"birthday", "naming_ceremony"}

    # Create first guest
    g1_resp = client.post(
        "/api/guests",
        json={
            "full_name": "Ramesh Kulkarni",
            "salutation": "Uncle",
            "mobile_raw": "98765 43210",
            "group_category": "Family",
            "host_side": "Paternal",
            "default_adults": 2,
            "default_kids": 1,
            "dietary_pref": "Veg",
            "invite_birthday": True,
            "invite_naming_ceremony": True,
        },
    )
    assert g1_resp.status_code == 201
    g1 = g1_resp.json()
    assert g1["whatsapp_e164"] == "+919876543210"

    # Duplicate phone rejected with 409 by default
    dup_resp = client.post(
        "/api/guests",
        json={
            "full_name": "Sunita Kulkarni",
            "mobile_raw": "+919876543210",
            "invite_birthday": True,
            "invite_naming_ceremony": False,
        },
    )
    assert dup_resp.status_code == 409
    assert dup_resp.json()["code"] == "DUPLICATE_PHONE"

    # Allowed when explicitly confirmed
    dup_ok = client.post(
        "/api/guests",
        json={
            "full_name": "Sunita Kulkarni",
            "mobile_raw": "+919876543210",
            "invite_birthday": True,
            "invite_naming_ceremony": False,
            "allow_duplicate": True,
        },
    )
    assert dup_ok.status_code == 201
    assert dup_ok.json()["is_duplicate_phone"] is True

    # Preview combined invite for g1
    prev = client.post("/api/whatsapp/preview", json={"guest_id": g1["id"], "scope": "auto"})
    assert prev.status_code == 200
    assert prev.json()["scope"] == "both"
    assert prev.json()["wa_url"].startswith("https://wa.me/919876543210?text=")

    # Send via wa_me marks both events as Sent
    send_res = client.post(
        "/api/whatsapp/send",
        json={"guest_id": g1["id"], "scope": "both", "provider": "wa_me", "mark_status": "Sent"},
    )
    assert send_res.status_code == 200
    assert send_res.json()["ok"] is True
    assert send_res.json()["invite_status"] == "Sent"

    # RSVP update
    rsvp_res = client.patch(
        f"/api/invitations/{g1['id']}/birthday",
        json={"rsvp_status": "Confirmed", "confirmed_adults": 3, "confirmed_kids": 1},
    )
    assert rsvp_res.status_code == 200

    dash = client.get("/api/dashboard").json()
    assert dash["total_families"] == 2
    assert dash["duplicate_phone_guests"] == 2
    assert dash["events"]["birthday"]["rsvp_confirmed"] == 1
    assert dash["events"]["birthday"]["confirmed_adults"] == 3
    assert dash["events"]["naming_ceremony"]["sent_families"] == 1

    # Queue should still have Sunita (Birthday only)
    q = client.get("/api/whatsapp/queue?mode=not_sent").json()
    assert len(q) == 1
    assert q[0]["full_name"] == "Sunita Kulkarni"
    assert q[0]["recommended_scope"] == "birthday"

    # Cloud API gracefully fails with helpful error when unconfigured
    cloud_fail = client.post(
        "/api/whatsapp/send",
        json={"guest_id": dup_ok.json()["id"], "scope": "birthday", "provider": "cloud_api"},
    )
    assert cloud_fail.status_code == 200
    assert cloud_fail.json()["ok"] is False
    assert "not configured" in cloud_fail.json()["error_detail"].lower()


def test_csv_import_and_export(client: TestClient):
    csv_text = (
        "full_name,mobile,group,adults,kids,invite_birthday,invite_naming_ceremony\n"
        "Anita Rao,9811122233,Friends,2,1,yes,yes\n"
        "Anita Dup,09811122233,Friends,1,0,yes,no\n"
        "Bad Number,123,Friends,1,0,yes,yes\n"
    )
    # Preview
    prev = client.post(
        "/api/import/csv?commit=false&skip_duplicates=true",
        files={"file": ("guests.csv", io.BytesIO(csv_text.encode("utf-8")), "text/csv")},
    )
    assert prev.status_code == 200
    assert prev.json()["summary"] == {"ready_or_imported": 1, "skipped": 1, "errors": 1}
    assert client.get("/api/guests").json() == []

    # Commit
    imp = client.post(
        "/api/import/csv?commit=true&skip_duplicates=true",
        files={"file": ("guests.csv", io.BytesIO(csv_text.encode("utf-8")), "text/csv")},
    )
    assert imp.status_code == 200
    assert imp.json()["summary"]["ready_or_imported"] == 1
    assert len(client.get("/api/guests").json()) == 1

    # Export CSV
    exp = client.get("/api/export/csv")
    assert exp.status_code == 200
    assert "Anita Rao" in exp.text
    assert "+919811122233" in exp.text


def test_cloud_api_adapter_mocked(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("WHATSAPP_PROVIDER", "cloud_api")
    monkeypatch.setenv("META_WA_ACCESS_TOKEN", "test-token")
    monkeypatch.setenv("META_WA_PHONE_NUMBER_ID", "123456789")

    g = client.post(
        "/api/guests",
        json={"full_name": "Cloud Guest", "mobile_raw": "9888877777"},
    ).json()

    with patch(
        "backend.main.send_via_cloud_api",
        new=AsyncMock(
            return_value={
                "ok": True,
                "status": "sent",
                "provider_message_id": "wamid.test123",
                "error_detail": "",
            }
        ),
    ):
        res = client.post(
            "/api/whatsapp/send",
            json={"guest_id": g["id"], "scope": "both", "provider": "cloud_api"},
        )
        assert res.status_code == 200
        assert res.json()["ok"] is True
        assert res.json()["provider_message_id"] == "wamid.test123"

    # Webhook updates delivered status
    wh = client.post(
        "/api/webhooks/whatsapp",
        json={
            "entry": [
                {
                    "changes": [
                        {
                            "value": {
                                "statuses": [{"id": "wamid.test123", "status": "delivered"}]
                            }
                        }
                    ]
                }
            ]
        },
    )
    assert wh.status_code == 200
    assert wh.json()["updated"] == 1
    refreshed = client.get(f"/api/guests/{g['id']}").json()
    assert refreshed["invitations"]["birthday"]["invite_status"] == "Delivered"
    assert refreshed["invitations"]["naming_ceremony"]["invite_status"] == "Delivered"


def test_bulk_send_wa_me_and_cloud_api(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    g1 = client.post("/api/guests", json={"full_name": "Guest One", "mobile_raw": "9810010001"}).json()
    g2 = client.post("/api/guests", json={"full_name": "Guest Two", "mobile_raw": "9810010002"}).json()
    g3 = client.post("/api/guests", json={"full_name": "No Phone Guest", "mobile_raw": ""}).json()

    # wa_me batch prepare
    res = client.post(
        "/api/whatsapp/bulk-send",
        json={
            "guest_ids": [g1["id"], g2["id"], g3["id"]],
            "scope": "auto",
            "provider": "wa_me",
            "mark_status": "Opened in WA",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["summary"] == {"total": 3, "ok": 2, "failed": 0, "skipped": 1}
    assert body["results"][0]["wa_web_url"].startswith("https://web.whatsapp.com/send?phone=919810010001")
    assert body["results"][1]["wa_web_url"].startswith("https://web.whatsapp.com/send?phone=919810010002")

    # Unconfigured Cloud API fails cleanly
    unconf = client.post(
        "/api/whatsapp/bulk-send",
        json={"guest_ids": [g1["id"]], "provider": "cloud_api"},
    )
    assert unconf.status_code == 200
    assert unconf.json()["cloud_api_ready"] is False
    assert unconf.json()["ok"] is False

    # Configured Cloud API sends to all selected guests with mocked HTTP
    monkeypatch.setenv("META_WA_ACCESS_TOKEN", "tok")
    monkeypatch.setenv("META_WA_PHONE_NUMBER_ID", "99999")
    with patch(
        "backend.main.send_via_cloud_api",
        new=AsyncMock(return_value={"ok": True, "status": "sent", "provider_message_id": "wamid.bulk", "error_detail": ""}),
    ):
        cres = client.post(
            "/api/whatsapp/bulk-send",
            json={"guest_ids": [g1["id"], g2["id"]], "provider": "cloud_api", "delay_ms": 0},
        )
    assert cres.status_code == 200
    assert cres.json()["summary"] == {"total": 2, "ok": 2, "failed": 0, "skipped": 0}
    assert client.get(f"/api/guests/{g1['id']}").json()["invitations"]["birthday"]["invite_status"] == "Sent"


def test_login_auth_flow(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("INVITE_DB_PATH", str(tmp_path / "auth_test.db"))
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setenv("AUTH_USERNAME", "rautadmin")
    monkeypatch.setenv("AUTH_PASSCODE", "secret123")
    monkeypatch.setenv("AUTH_SECRET", "unit-test-signing-secret")
    monkeypatch.setenv("PUBLIC_BASE_URL", "")

    import backend.main as main_mod

    importlib.reload(main_mod)
    main_mod.init_db()
    auth_client = TestClient(main_mod.app)

    # Unauthenticated '/' redirects to /login; API returns 401
    r_root = auth_client.get("/", follow_redirects=False)
    assert r_root.status_code == 302
    assert r_root.headers["location"] == "/login"
    assert auth_client.get("/login").status_code == 200
    assert auth_client.get("/api/guests").status_code == 401

    # Public routes stay accessible without login (health + shared card image)
    assert auth_client.get("/api/health").status_code == 200
    assert auth_client.get("/api/card-image?lang=mr").status_code == 200

    # Wrong passcode fails
    bad = auth_client.post("/api/auth/login", json={"username": "rautadmin", "passcode": "wrong"})
    assert bad.status_code == 401

    # Valid login sets session cookie and unlocks dashboard + APIs
    ok = auth_client.post("/api/auth/login", json={"username": "rautadmin", "passcode": "secret123"})
    assert ok.status_code == 200
    assert auth_client.get("/", follow_redirects=False).status_code == 200
    assert auth_client.get("/api/guests").status_code == 200

    # Logout clears session
    assert auth_client.post("/api/auth/logout").status_code == 200
    assert auth_client.get("/api/guests").status_code == 401


def test_google_oauth_flow(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("INVITE_DB_PATH", str(tmp_path / "google_auth.db"))
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setenv("AUTH_SECRET", "unit-test-google-secret")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client-id.apps.googleusercontent.com")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "GOCSPX-test-secret")
    monkeypatch.setenv("AUTH_ALLOWED_EMAILS", "allowed@gmail.com")
    monkeypatch.setenv("PUBLIC_BASE_URL", "")

    import backend.main as main_mod

    importlib.reload(main_mod)
    main_mod.init_db()
    gclient = TestClient(main_mod.app)

    assert gclient.get("/api/auth/status").json()["google_enabled"] is True

    # Step 1: /api/auth/google/login redirects to Google with state cookie
    start = gclient.get("/api/auth/google/login", follow_redirects=False)
    assert start.status_code == 302
    assert "accounts.google.com/o/oauth2/v2/auth" in start.headers["location"]
    state_cookie = start.cookies.get("oauth_state")
    assert state_cookie

    # Reject mismatched state
    bad_state = gclient.get(
        "/api/auth/google/callback?code=abc&state=wrong.state",
        cookies={"oauth_state": state_cookie},
        follow_redirects=False,
    )
    assert bad_state.status_code == 302
    assert "/login?error=" in bad_state.headers["location"]

    class _FakeResp:
        def __init__(self, status_code: int, payload: dict):
            self.status_code = status_code
            self._payload = payload
            self.content = b"{}"

        def json(self):
            return self._payload

    # Step 2a: Unlisted Google email is blocked
    with (
        patch("httpx.AsyncClient.post", new=AsyncMock(return_value=_FakeResp(200, {"access_token": "tok"}))),
        patch(
            "httpx.AsyncClient.get",
            new=AsyncMock(return_value=_FakeResp(200, {"email": "stranger@gmail.com", "email_verified": True})),
        ),
    ):
        denied = gclient.get(
            f"/api/auth/google/callback?code=abc&state={state_cookie}",
            cookies={"oauth_state": state_cookie},
            follow_redirects=False,
        )
    assert denied.status_code == 302
    assert "not+authorized" in denied.headers["location"] or "not%20authorized" in denied.headers["location"]
    assert gclient.get("/api/guests").status_code == 401

    # Step 2b: Allowlisted verified email succeeds & sets session cookie
    with (
        patch("httpx.AsyncClient.post", new=AsyncMock(return_value=_FakeResp(200, {"access_token": "tok"}))),
        patch(
            "httpx.AsyncClient.get",
            new=AsyncMock(return_value=_FakeResp(200, {"email": "allowed@gmail.com", "email_verified": True})),
        ),
    ):
        allowed = gclient.get(
            f"/api/auth/google/callback?code=abc&state={state_cookie}",
            cookies={"oauth_state": state_cookie},
            follow_redirects=False,
        )
    assert allowed.status_code == 302
    assert allowed.headers["location"] == "/"
    assert gclient.get("/api/guests").status_code == 200


def test_public_rsvp_mr_and_en_flow(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("INVITE_DB_PATH", str(tmp_path / "rsvp_test.db"))
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setenv("AUTH_USERNAME", "rautadmin")
    monkeypatch.setenv("AUTH_PASSCODE", "secret123")
    monkeypatch.setenv("AUTH_SECRET", "unit-test-rsvp-secret")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://invite.example.com")
    monkeypatch.setenv("PUBLIC_RSVP_BASE_URL", "")
    monkeypatch.setenv("PUBLIC_RSVP_SYNC_URL", "")

    import backend.main as main_mod

    importlib.reload(main_mod)
    main_mod.init_db()
    admin = TestClient(main_mod.app)
    guest_client = TestClient(main_mod.app)

    # Admin logs in and creates a guest invited to both events
    assert admin.post("/api/auth/login", json={"username": "rautadmin", "passcode": "secret123"}).status_code == 200
    g = admin.post(
        "/api/guests",
        json={
            "salutation": "Mr & Mrs",
            "full_name": "Kulkarni",
            "mobile_raw": "9876501234",
            "default_adults": 2,
            "default_kids": 1,
            "invite_birthday": True,
            "invite_naming_ceremony": True,
        },
    ).json()
    token = g["rsvp_token"]
    assert g["rsvp_url_mr"] == f"https://invite.example.com/rsvp/{token}?lang=mr"
    assert g["rsvp_url_en"] == f"https://invite.example.com/rsvp/{token}?lang=en"

    # WhatsApp preview embeds lang=mr for Marathi template and lang=en for English template
    tpls = admin.get("/api/templates").json()
    mr_both = next(t for t in tpls if t["event_scope"] == "both" and t["is_default"] == 1)
    en_both = next(t for t in tpls if t["event_scope"] == "both" and t["is_default"] == 0)
    prev_mr = admin.post("/api/whatsapp/preview", json={"guest_id": g["id"], "template_id": mr_both["id"]}).json()
    prev_en = admin.post("/api/whatsapp/preview", json={"guest_id": g["id"], "template_id": en_both["id"]}).json()
    assert f"/rsvp/{token}?lang=mr" in prev_mr["rendered_message"]
    assert f"/rsvp/{token}?lang=en" in prev_en["rendered_message"]

    # Public RSVP pages & API work WITHOUT login
    assert guest_client.get("/rsvp?lang=mr").status_code == 200
    assert guest_client.get(f"/rsvp/{token}?lang=en").status_code == 200
    assert guest_client.get("/api/rsvp/999-badtoken").status_code == 404

    # Lookup by phone number finds the signed RSVP links
    lookup = guest_client.post("/api/rsvp/lookup", json={"mobile": "98765 01234"})
    assert lookup.status_code == 200
    assert lookup.json()["matches"][0]["rsvp_url_mr"].endswith(f"/rsvp/{token}?lang=mr")
    assert lookup.json()["matches"][0]["rsvp_url_en"].endswith(f"/rsvp/{token}?lang=en")

    # Fetch guest RSVP payload (does not leak private phone number)
    info = guest_client.get(f"/api/rsvp/{token}?lang=mr")
    assert info.status_code == 200
    body = info.json()
    assert body["lang"] == "mr"
    assert body["display_name"] == "Mr. & Mrs. Kulkarni"
    assert body["dietary_options"] == ["Veg"]
    assert body["dietary_pref"] == "Veg"
    assert body["default_dietary_pref"] == "Veg"
    assert "9876501234" not in str(body)
    assert len(body["events"]) == 2

    # Submit RSVP: Confirmed for birthday (3 adults, 2 kids), Declined for naming_ceremony
    sub = guest_client.post(
        f"/api/rsvp/{token}",
        json={
            "dietary_pref": "Veg",
            "responses": [
                {
                    "event_slug": "birthday",
                    "rsvp_status": "Confirmed",
                    "confirmed_adults": 3,
                    "confirmed_kids": 2,
                    "blessing_or_gift_note": "Happy Birthday Aarya!",
                },
                {
                    "event_slug": "naming_ceremony",
                    "rsvp_status": "Declined",
                    "confirmed_adults": 9,
                    "confirmed_kids": 9,
                    "blessing_or_gift_note": "Sending blessings!",
                },
            ],
        },
    )
    assert sub.status_code == 200
    assert sub.json()["ok"] is True
    assert sub.json()["updated_events"] == 2

    # Admin sees updated RSVP, headcounts (0/0 for Declined), dietary preference & notes
    refreshed = admin.get(f"/api/guests/{g['id']}").json()
    assert refreshed["dietary_pref"] == "Veg"
    assert refreshed["invitations"]["birthday"]["rsvp_status"] == "Confirmed"
    assert refreshed["invitations"]["birthday"]["confirmed_adults"] == 3
    assert refreshed["invitations"]["birthday"]["confirmed_kids"] == 2
    assert refreshed["invitations"]["birthday"]["blessing_or_gift_note"] == "Happy Birthday Aarya!"
    assert refreshed["invitations"]["naming_ceremony"]["rsvp_status"] == "Declined"
    assert refreshed["invitations"]["naming_ceremony"]["confirmed_adults"] == 0
    assert refreshed["invitations"]["naming_ceremony"]["confirmed_kids"] == 0
    assert refreshed["invitations"]["naming_ceremony"]["blessing_or_gift_note"] == "Sending blessings!"

    # Admin configures custom meal options & default meal via /api/settings
    updated_settings = admin.put(
        "/api/settings",
        json={
            "default_country_code": "91",
            "family_signature": "Raut Family",
            "combined_invite_preference": "combined",
            "rsvp_meal_options": "Veg, Jain, Vegan",
            "rsvp_default_meal": "Jain",
        },
    )
    assert updated_settings.status_code == 200
    assert updated_settings.json()["rsvp_meal_options"] == "Veg, Jain, Vegan"
    assert updated_settings.json()["rsvp_default_meal"] == "Jain"

    g2 = admin.post(
        "/api/guests",
        json={
            "salutation": "Ms",
            "full_name": "Deshmukh",
            "mobile_raw": "9876509999",
            "invite_birthday": True,
        },
    ).json()
    info2 = guest_client.get(f"/api/rsvp/{g2['rsvp_token']}?lang=en").json()
    assert info2["dietary_options"] == ["Veg", "Jain", "Vegan"]
    assert info2["default_dietary_pref"] == "Jain"
    assert info2["dietary_pref"] == "Jain"

    sub2 = guest_client.post(
        f"/api/rsvp/{g2['rsvp_token']}",
        json={
            "dietary_pref": "Vegan",
            "responses": [{"event_slug": "birthday", "rsvp_status": "Confirmed"}],
        },
    )
    assert sub2.status_code == 200
    assert admin.get(f"/api/guests/{g2['id']}").json()["dietary_pref"] == "Vegan"
