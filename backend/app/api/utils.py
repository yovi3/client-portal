import datetime
import hashlib
import secrets
from urllib.parse import urlparse

from fastapi import HTTPException, Response
from sqlalchemy.orm import Session

from .. import auth, crud, models
from ..config import get_settings


settings = get_settings()

PERSONNEL_ROLES = {"lawyer", "accounting", "other", "case manager", "admin"}
OAUTH_STATE_COOKIE = "oauth_state"
OAUTH_NONCE_COOKIE = "oauth_nonce"
REFRESH_GRACE_SECONDS = 30


def utcnow() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def as_utc(value: datetime.datetime | None) -> datetime.datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=datetime.timezone.utc)


def hash_session_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def normalize_origin(url: str | None) -> str | None:
    if not url:
        return None
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"


def allowed_origins(host: str | None = None, forwarded_host: str | None = None, scheme: str = "http") -> set[str]:
    origins: set[str] = set()
    for candidate in [*settings.cors_allow_origins, settings.client_base_url, settings.backend_base_url]:
        norm = normalize_origin(candidate)
        if norm:
            origins.add(norm)
    for h in (host, forwarded_host):
        clean = (h or "").split(",")[0].strip().lower()
        if clean:
            origins.add(f"{scheme.lower()}://{clean}")
            origins.add(f"https://{clean}")
    return origins


def is_allowed_origin(origin_or_referer: str | None, host: str | None = None, forwarded_host: str | None = None, scheme: str = "http") -> bool:
    norm = normalize_origin(origin_or_referer)
    if not norm:
        return False
    return norm in allowed_origins(host=host, forwarded_host=forwarded_host, scheme=scheme)


def _cookie_kwargs() -> dict:
    samesite = settings.cookie_samesite
    # Browsers require Secure when SameSite=None.
    secure = True if (samesite == "none" or settings.environment == "production") else settings.cookie_secure
    return {
        "httponly": True,
        "samesite": samesite,
        "secure": secure,
        "path": "/",
    }


def require_role(user: models.User, allowed_roles: set[str]):
    if user.role not in allowed_roles:
        raise HTTPException(status_code=403, detail="Forbidden")


def require_admin_user(user: models.User):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin role required.")


def require_permission(db: Session, user: models.User, permission: str):
    if not crud.role_has_permission(db, user.role, permission):
        raise HTTPException(status_code=403, detail="Forbidden")


def ensure_case_access(db: Session, user: models.User, case_id: int):
    case = crud.get_case_by_id(db, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    if user.role == "admin":
        return case
    if user.role == "client":
        if any(c.id == user.id for c in case.clients):
            return case
        raise HTTPException(status_code=403, detail="Forbidden")
    if user.role in PERSONNEL_ROLES:
        if any(p.id == user.id for p in case.personnel):
            return case
        raise HTTPException(status_code=403, detail="Forbidden")
    raise HTTPException(status_code=403, detail="Forbidden")


def set_auth_cookie(response: Response, user: models.User, session_id: int | None = None):
    payload = {"sub": str(user.id), "role": user.role}
    if session_id is not None:
        payload["sid"] = session_id
    token = auth.create_access_token(payload)
    max_age = settings.access_token_expire_minutes * 60
    response.set_cookie(
        settings.auth_cookie_name,
        token,
        max_age=max_age,
        **_cookie_kwargs(),
    )


def set_refresh_cookie(response: Response, raw_token: str, max_age: int):
    response.set_cookie(
        settings.refresh_cookie_name,
        raw_token,
        max_age=max(1, max_age),
        **_cookie_kwargs(),
    )


def clear_auth_cookies(response: Response):
    kwargs = _cookie_kwargs()
    kwargs.pop("httponly", None)
    response.delete_cookie(settings.auth_cookie_name, **kwargs)
    response.delete_cookie(settings.refresh_cookie_name, **kwargs)


def is_session_active(db: Session, session_id: int, user_id: int) -> bool:
    """Confirm the JWT's server-side session hasn't been revoked or expired."""
    session = db.get(models.UserSession, session_id)
    if not session or session.user_id != user_id or session.revoked_at is not None:
        return False
    expires_at = as_utc(session.expires_at)
    return bool(expires_at and utcnow() < expires_at)


def revoke_all_user_sessions(db: Session, user_id: int) -> int:
    """Sign a user out of every active browser session immediately."""
    now = utcnow()
    count = (
        db.query(models.UserSession)
        .filter(models.UserSession.user_id == user_id, models.UserSession.revoked_at.is_(None))
        .update({models.UserSession.revoked_at: now}, synchronize_session=False)
    )
    db.commit()
    return count


def create_session_cookies(response: Response, db: Session, user: models.User) -> models.UserSession:
    """Issue both the short-lived access JWT (bound to sid) and a rotating refresh session."""
    now = utcnow()
    raw_refresh = secrets.token_urlsafe(48)
    expires_at = now + datetime.timedelta(hours=settings.session_max_hours)
    session = models.UserSession(
        user_id=user.id,
        token_hash=hash_session_token(raw_refresh),
        created_at=now,
        last_seen_at=now,
        expires_at=expires_at,
    )
    db.add(session)
    # Trim stale rows for this user that expired or were revoked over a day ago.
    cutoff = now - datetime.timedelta(days=1)
    db.query(models.UserSession).filter(
        models.UserSession.user_id == user.id,
        (models.UserSession.expires_at < cutoff) | (models.UserSession.revoked_at < cutoff),
    ).delete(synchronize_session=False)
    db.commit()
    db.refresh(session)
    set_auth_cookie(response, user, session_id=session.id)
    set_refresh_cookie(response, raw_refresh, settings.session_max_hours * 3600)
    return session
