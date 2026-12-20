import importlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


def _setup_app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, **env_overrides):
    monkeypatch.setenv("RSVP_DB_PATH", str(tmp_path / "public_rsvp.db"))
    monkeypatch.delenv("RSVP_SYNC_TOKEN", raising=False)
    monkeypatch.setenv("RSVP_OPEN", "true")
    monkeypatch.setenv("RATE_LIMIT_GET_PER_MIN", "30")
    monkeypatch.setenv("RATE_LIMIT_POST_PER_MIN", "8")
    for k, v in env_overrides.items():
        monkeypatch.setenv(k, v)

    import backend.main as main_mod
    import backend.security as sec_mod

    importlib.reload(sec_mod)
    importlib.reload(main_mod)
    main_mod.rate_limiter.reset()
    main_mod.init_db()
    return main_mod, sec_mod, TestClient(main_mod.app)


def test_public_surface_isolation_and_security_headers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _, _, client = _setup_app(tmp_path, monkeypatch)

    # Admin, docs, and phone lookup endpoints must NOT exist on the public service
    assert client.get("/login").status_code == 404
    assert client.get("/api/guests").status_code == 404
    assert client.post("/api/rsvp/lookup", json={"rsvp_status": "Confirmed"}).status_code == 404
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404

    health = client.get("/healthz")
    assert health.status_code == 200
    assert health.headers["referrer-policy"] == "no-referrer"
    assert health.headers["x-frame-options"] == "DENY"
    assert health.headers["x-content-type-options"] == "nosniff"

    # Unsynced or short/tampered token returns 404
    res = client.get("/api/rsvp/42-unknown1234567890")
    assert res.status_code == 404
    assert res.headers["cache-control"] == "no-store"
    assert client.get("/rsvp/bad").status_code == 404


def test_sync_auth_and_unified_rsvp_flow(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _, _, client = _setup_app(
        tmp_path,
        monkeypatch,
        RSVP_SYNC_TOKEN="test-sync-bearer-secret-987654",
    )
    token = "11-a36b5800183d39141dd14d18"

    # Sync endpoints require the shared Bearer token
    assert client.post("/internal/sync/guests", json={"guests": []}).status_code == 401
    assert client.get("/internal/sync/responses").status_code == 401
    assert (
        client.post(
            "/internal/sync/guests",
            headers={"Authorization": "Bearer wrong-token"},
            json={"guests": []},
        ).status_code
        == 401
    )

    # Push sanitized guest manifest (zero signing secret needed on public service)
    sync_res = client.post(
        "/internal/sync/guests",
        headers={"Authorization": "Bearer test-sync-bearer-secret-987654"},
        json={
            "family_signature": "Raut Family",
            "rsvp_meal_options": "Veg",
            "rsvp_default_meal": "Veg",
            "guests": [
                {
                    "token": token,
                    "guest_id": 11,
                    "display_name": "Mr. & Mrs. Kulkarni",
                    "default_adults": 2,
                    "default_kids": 1,
                    "invited_events": ["birthday", "naming_ceremony"],
                }
            ],
        },
    )
    assert sync_res.status_code == 200
    assert sync_res.json()["upserted"] == 1

    # Public page & API return both ceremonies in one unified payload
    assert client.get(f"/rsvp/{token}?lang=mr").status_code == 200
    info = client.get(f"/api/rsvp/{token}?lang=en")
    assert info.status_code == 200
    body = info.json()
    assert body["display_name"] == "Mr. & Mrs. Kulkarni"
    assert len(body["events"]) == 2
    assert body["dietary_options"] == ["Veg"]
    assert body["dietary_pref"] == "Veg"

    # Honeypot bot submission is rejected
    bot_res = client.post(
        f"/api/rsvp/{token}",
        json={
            "rsvp_status": "Confirmed",
            "confirmed_adults": 2,
            "confirmed_kids": 0,
            "dietary_pref": "Veg",
            "website": "http://spam.example.com",
        },
    )
    assert bot_res.status_code == 400

    # Valid unified RSVP submission (single response covering both ceremonies)
    sub = client.post(
        f"/api/rsvp/{token}",
        json={
            "rsvp_status": "Confirmed",
            "confirmed_adults": 3,
            "confirmed_kids": 1,
            "dietary_pref": "Veg",
            "blessing_or_gift_note": "See you at both celebrations!",
            "website": "",
        },
    )
    assert sub.status_code == 200
    assert sub.json()["rsvp_status"] == "Confirmed"
    assert sub.json()["confirmed_adults"] == 3

    # Admin pulls unsynced responses and acknowledges them
    pulled = client.get(
        "/internal/sync/responses?only_unsynced=true",
        headers={"Authorization": "Bearer test-sync-bearer-secret-987654"},
    )
    assert pulled.status_code == 200
    rows = pulled.json()["responses"]
    assert len(rows) == 1
    assert rows[0]["guest_id"] == 11
    assert rows[0]["confirmed_adults"] == 3
    assert rows[0]["dietary_pref"] == "Veg"

    ack = client.post(
        "/internal/sync/ack",
        headers={"Authorization": "Bearer test-sync-bearer-secret-987654"},
        json={"token_hashes": [rows[0]["token_hash"]]},
    )
    assert ack.status_code == 200
    assert ack.json()["acked"] == 1


def test_sync_token_required_and_rate_limit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _, _, client = _setup_app(
        tmp_path,
        monkeypatch,
        RSVP_SYNC_TOKEN="test-sync-bearer-secret-987654",
        RATE_LIMIT_POST_PER_MIN="2",
    )
    token = "5-9168de05c003d2d98e5ec8cf"

    # Sync stays closed without the shared bearer token
    assert client.post("/internal/sync/guests", json={"guests": []}).status_code == 401
    assert (
        client.post(
            "/internal/sync/guests",
            headers={"Authorization": "Bearer wrong-token"},
            json={"guests": []},
        ).status_code
        == 401
    )

    res = client.post(
        "/internal/sync/guests",
        headers={"Authorization": "Bearer test-sync-bearer-secret-987654"},
        json={
            "guests": [
                {
                    "token": token,
                    "guest_id": 5,
                    "display_name": "Patil Family",
                    "default_adults": 2,
                    "default_kids": 0,
                    "invited_events": ["birthday", "naming_ceremony"],
                }
            ]
        },
    )
    assert res.status_code == 200

    payload = {"rsvp_status": "Confirmed", "confirmed_adults": 2, "confirmed_kids": 0, "dietary_pref": "Veg"}
    assert client.post(f"/api/rsvp/{token}", json=payload).status_code == 200
    assert client.post(f"/api/rsvp/{token}", json=payload).status_code == 200
    assert client.post(f"/api/rsvp/{token}", json=payload).status_code == 429

    monkeypatch.setenv("RSVP_OPEN", "false")
    assert client.post(f"/api/rsvp/{token}", json=payload).status_code == 403
