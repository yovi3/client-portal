"""Session lifecycle tests: refresh rotation, multi-tab grace window, reuse revocation,
idle timeout, absolute max cap, and server-side sign-out revocation."""
import datetime

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import auth, models
from app.api.utils import hash_session_token, utcnow
from app.config import get_settings
from app.database import SessionLocal
from app.main import app
from tests.conftest import PASSWORD


def _get_session(refresh_token: str) -> models.UserSession | None:
    db = SessionLocal()
    try:
        h = hash_session_token(refresh_token)
        return (
            db.query(models.UserSession)
            .filter(
                (models.UserSession.token_hash == h)
                | (models.UserSession.previous_token_hash == h)
            )
            .first()
        )
    finally:
        db.close()


def test_login_sets_access_and_refresh_cookies(staff):
    settings = get_settings()
    assert staff.cookies.get(settings.auth_cookie_name)
    refresh = staff.cookies.get(settings.refresh_cookie_name)
    assert refresh
    session = _get_session(refresh)
    assert session is not None
    assert session.user_id == 1
    assert session.revoked_at is None


def test_refresh_rotates_token_and_reissues_access_after_expiry(staff):
    settings = get_settings()
    first_refresh = staff.cookies.get(settings.refresh_cookie_name)
    # Simulate an expired access_token by clearing only the access cookie.
    staff.cookies.delete(settings.auth_cookie_name)
    assert staff.get("/auth/me").status_code == 401

    res = staff.post("/auth/refresh", json={"active": True})
    assert res.status_code == 200, res.text
    second_refresh = staff.cookies.get(settings.refresh_cookie_name)
    assert second_refresh and second_refresh != first_refresh
    assert staff.get("/auth/me").status_code == 200


def test_background_refresh_keeps_session_without_bumping_idle_clock(staff):
    settings = get_settings()
    refresh = staff.cookies.get(settings.refresh_cookie_name)
    past = utcnow() - datetime.timedelta(minutes=25)
    db = SessionLocal()
    try:
        sess = db.query(models.UserSession).filter_by(token_hash=hash_session_token(refresh)).one()
        sess.last_seen_at = past
        db.commit()
    finally:
        db.close()

    res = staff.post("/auth/refresh", json={"active": False})
    assert res.status_code == 200, res.text

    new_refresh = staff.cookies.get(settings.refresh_cookie_name)
    sess = _get_session(new_refresh)
    assert abs((sess.last_seen_at.replace(tzinfo=datetime.timezone.utc) - past).total_seconds()) < 2


def test_concurrent_tab_grace_window_allows_previous_token_briefly(staff, anonymous):
    settings = get_settings()
    first_refresh = staff.cookies.get(settings.refresh_cookie_name)

    # Tab A rotates the refresh token.
    assert staff.post("/auth/refresh", json={"active": True}).status_code == 200
    second_refresh = staff.cookies.get(settings.refresh_cookie_name)
    assert second_refresh != first_refresh

    # Tab B arrives milliseconds later with the old refresh cookie inside the 30s grace window.
    anonymous.cookies.set(settings.refresh_cookie_name, first_refresh)
    tab_b = anonymous.post("/auth/refresh", json={"active": True})
    assert tab_b.status_code == 200, tab_b.text
    assert anonymous.cookies.get(settings.auth_cookie_name)
    # Tab A's rotated token must still work.
    assert staff.post("/auth/refresh", json={"active": True}).status_code == 200


def test_replaying_old_token_after_grace_window_revokes_session(staff, anonymous):
    settings = get_settings()
    first_refresh = staff.cookies.get(settings.refresh_cookie_name)
    assert staff.post("/auth/refresh", json={"active": True}).status_code == 200
    second_refresh = staff.cookies.get(settings.refresh_cookie_name)

    # Move grace window into the past.
    db = SessionLocal()
    try:
        sess = db.query(models.UserSession).filter_by(token_hash=hash_session_token(second_refresh)).one()
        sess.previous_token_grace_until = utcnow() - datetime.timedelta(seconds=5)
        db.commit()
    finally:
        db.close()

    anonymous.cookies.set(settings.refresh_cookie_name, first_refresh)
    assert anonymous.post("/auth/refresh", json={"active": True}).status_code == 401
    # Entire session is now revoked, so even the newer token is rejected.
    assert staff.post("/auth/refresh", json={"active": True}).status_code == 401


def test_idle_timeout_revokes_session(staff):
    settings = get_settings()
    refresh = staff.cookies.get(settings.refresh_cookie_name)
    db = SessionLocal()
    try:
        sess = db.query(models.UserSession).filter_by(token_hash=hash_session_token(refresh)).one()
        sess.last_seen_at = utcnow() - datetime.timedelta(minutes=settings.session_idle_minutes + 1)
        db.commit()
    finally:
        db.close()

    res = staff.post("/auth/refresh", json={"active": False})
    assert res.status_code == 401
    sess = _get_session(refresh)
    assert sess.revoked_at is not None


def test_absolute_max_lifetime_forces_relogin(staff):
    settings = get_settings()
    refresh = staff.cookies.get(settings.refresh_cookie_name)
    db = SessionLocal()
    try:
        sess = db.query(models.UserSession).filter_by(token_hash=hash_session_token(refresh)).one()
        sess.expires_at = utcnow() - datetime.timedelta(seconds=10)
        db.commit()
    finally:
        db.close()

    res = staff.post("/auth/refresh", json={"active": True})
    assert res.status_code == 401
    sess = _get_session(refresh)
    assert sess.revoked_at is not None


def test_logout_revokes_session_server_side(staff, anonymous):
    settings = get_settings()
    saved_access = staff.cookies.get(settings.auth_cookie_name)
    saved_refresh = staff.cookies.get(settings.refresh_cookie_name)
    assert staff.post("/auth/logout").status_code == 200

    # Both the captured access JWT (via sid check) and refresh cookie fail immediately.
    anonymous.cookies.set(settings.auth_cookie_name, saved_access)
    assert anonymous.get("/auth/me").status_code == 401
    anonymous.cookies.set(settings.refresh_cookie_name, saved_refresh)
    assert anonymous.post("/auth/refresh", json={"active": True}).status_code == 401
    sess = _get_session(saved_refresh)
    assert sess.revoked_at is not None


def test_logout_all_revokes_every_device_immediately():
    settings = get_settings()
    with TestClient(app) as device_a, TestClient(app) as device_b:
        assert device_a.post("/auth/login", json={"email": "staff@example.com", "password": PASSWORD}).status_code == 200
        assert device_b.post("/auth/login", json={"email": "staff@example.com", "password": PASSWORD}).status_code == 200
        assert device_b.get("/auth/me").status_code == 200

        res = device_a.post("/auth/logout-all")
        assert res.status_code == 200, res.text
        assert res.json()["revoked"] == 2

        # Device B's existing access JWT and refresh cookie are both rejected immediately.
        assert device_b.get("/auth/me").status_code == 401
        assert device_b.post("/auth/refresh", json={"active": True}).status_code == 401
        assert not device_a.cookies.get(settings.refresh_cookie_name)


def test_csrf_middleware_blocks_cross_site_cookie_mutations(staff):
    # Cross-site Origin on cookie-authenticated POST is blocked.
    bad_origin = staff.post(
        "/leads",
        json={"lead_number": "9001"},
        headers={"Origin": "https://evil.example"},
    )
    assert bad_origin.status_code == 403

    # Cross-site fetch metadata without an allowed Origin is blocked.
    bad_fetch = staff.post(
        "/leads",
        json={"lead_number": "9002"},
        headers={"Sec-Fetch-Site": "cross-site"},
    )
    assert bad_fetch.status_code == 403

    # Explicitly allowlisted client origin succeeds.
    ok = staff.post(
        "/leads",
        json={"lead_number": "9003"},
        headers={"Origin": "http://portal.test"},
    )
    assert ok.status_code == 201, ok.text


def test_websocket_rejects_evil_origin_and_revoked_session(staff):
    settings = get_settings()
    access = staff.cookies.get(settings.auth_cookie_name)

    # Cross-site WebSocket handshake is rejected with policy violation 1008.
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with staff.websocket_connect("/ws/staff/activity", headers={"Origin": "https://evil.example"}):
            pass
    assert exc_info.value.code == 1008

    # Allowed origin succeeds while session is active.
    with staff.websocket_connect("/ws/staff/activity", headers={"Origin": "http://portal.test"}):
        pass

    # After logout, the previously captured access JWT can no longer open a WebSocket.
    assert staff.post("/auth/logout").status_code == 200
    staff.cookies.set(settings.auth_cookie_name, access)
    with pytest.raises(WebSocketDisconnect) as exc_revoked:
        with staff.websocket_connect("/ws/staff/activity", headers={"Origin": "http://portal.test"}):
            pass
    assert exc_revoked.value.code == 1008


def test_login_rate_limit_blocks_brute_force(anonymous):
    for _ in range(10):
        res = anonymous.post("/auth/login", json={"email": "staff@example.com", "password": "wrong-password"})
        assert res.status_code == 401
    blocked = anonymous.post("/auth/login", json={"email": "staff@example.com", "password": PASSWORD})
    assert blocked.status_code == 429
    assert int(blocked.headers.get("Retry-After", "0")) >= 1


def test_role_change_revokes_target_user_sessions(staff):
    db = SessionLocal()
    try:
        db.add(models.User(
            id=99, email="admin@example.com", name="Ada Admin", first_name="Ada", last_name="Admin",
            role="admin", hashed_password=auth.hash_password(PASSWORD), auth_provider="local",
        ))
        db.commit()
    finally:
        db.close()

    assert staff.get("/auth/me").status_code == 200
    with TestClient(app) as admin:
        assert admin.post("/auth/login", json={"email": "admin@example.com", "password": PASSWORD}).status_code == 200
        res = admin.patch("/users/1/role", json={"role": "lawyer"})
        assert res.status_code == 200, res.text

    # Staff user's old access and refresh cookies are immediately invalid after role change.
    assert staff.get("/auth/me").status_code == 401
    assert staff.post("/auth/refresh", json={"active": True}).status_code == 401
